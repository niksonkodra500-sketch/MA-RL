package com.agentcodebase.app;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.net.DhcpInfo;
import android.net.wifi.WifiManager;
import android.os.Bundle;
import android.view.View;
import android.widget.AdapterView;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.Set;

/**
 * Agent Codebase client.
 *
 * Connects to agent_server.py (this workspace): it broadcasts a small UDP
 * discovery packet on the local Wi-Fi/LAN, the server replies with its HTTP
 * URL, and the app connects automatically. Manual URL entry remains as a
 * fallback (emulator default http://10.0.2.2:8765 reaches the host machine).
 * Tap an agent, tap Run, and watch the job log poll in here. The server is
 * unauthenticated by design — trusted networks only (see agent_server.py).
 */
public class MainActivity extends Activity {

    private static final String DISCOVERY_MAGIC = "AGENT_CODEBASE_DISCOVER_V1";
    private static final int DISCOVERY_PORT = 8766;
    private static final int DEFAULT_PORT = 8765;

    private EditText urlInput;
    private TextView statusView;
    private TextView selectedView;
    private TextView logView;
    private ListView agentList;
    private final ArrayList<String> agentIds = new ArrayList<>();
    private final ArrayList<String> agentLabels = new ArrayList<>();
    private String selectedId = null;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(24, 24, 24, 24);

        TextView title = new TextView(this);
        title.setText("Agent Codebase");
        title.setTextSize(22);
        root.addView(title);

        urlInput = new EditText(this);
        SharedPreferences prefs = getSharedPreferences("agent_codebase", MODE_PRIVATE);
        urlInput.setText(prefs.getString("server_url", "http://10.0.2.2:8765"));
        urlInput.setSingleLine(true);
        root.addView(urlInput);

        Button connectBtn = new Button(this);
        connectBtn.setText("Connect this agent");
        root.addView(connectBtn);

        statusView = new TextView(this);
        statusView.setText("Searching this Wi-Fi/LAN for the agent server ...");
        root.addView(statusView);

        agentList = new ListView(this);
        root.addView(agentList);

        selectedView = new TextView(this);
        selectedView.setText("No agent selected");
        root.addView(selectedView);

        Button runBtn = new Button(this);
        runBtn.setText("Run selected agent");
        root.addView(runBtn);

        logView = new TextView(this);
        logView.setTextSize(12);
        logView.setTypeface(android.graphics.Typeface.MONOSPACE);
        logView.setTextIsSelectable(true);
        ScrollView scroll = new ScrollView(this);
        scroll.addView(logView);
        root.addView(scroll, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));

        setContentView(root);

        connectBtn.setOnClickListener(v -> connectThisAgent());
        runBtn.setOnClickListener(v -> runSelected());
        agentList.setOnItemClickListener((AdapterView<?> parent, View view, int pos, long id) -> {
            selectedId = agentIds.get(pos);
            selectedView.setText("Selected: " + selectedId);
        });

        connectThisAgent();
    }

    private String baseUrl() {
        String s = urlInput.getText().toString().trim();
        while (s.endsWith("/")) s = s.substring(0, s.length() - 1);
        return s;
    }

    private void setStatus(String msg) {
        runOnUiThread(() -> statusView.setText(msg));
    }

    private void setLog(String msg) {
        runOnUiThread(() -> logView.setText(msg));
    }

    private void connectThisAgent() {
        setStatus("Searching this Wi-Fi/LAN for the agent server ...");
        new Thread(() -> {
            final String discovered = discoverAgentServer();
            runOnUiThread(() -> {
                if (discovered != null) {
                    urlInput.setText(discovered);
                    setStatus("Agent found at " + discovered + " — connecting ...");
                } else {
                    setStatus("Discovery found no server; trying " + baseUrl() + " ...");
                }
                connect();
            });
        }).start();
    }

    private String discoverAgentServer() {
        DatagramSocket socket = null;
        try {
            socket = new DatagramSocket();
            socket.setBroadcast(true);
            socket.setSoTimeout(4000);
            byte[] payload = DISCOVERY_MAGIC.getBytes(StandardCharsets.UTF_8);

            Set<String> targets = new LinkedHashSet<>();
            targets.add("255.255.255.255");
            String subnetBroadcast = subnetBroadcastAddress();
            if (subnetBroadcast != null) targets.add(subnetBroadcast);
            targets.add("10.0.2.2");   // Android emulator -> host machine
            targets.add("127.0.0.1");  // adb-forwarded/localhost setups

            for (String target : targets) {
                try {
                    DatagramPacket packet = new DatagramPacket(
                            payload, payload.length, InetAddress.getByName(target), DISCOVERY_PORT);
                    socket.send(packet);
                } catch (Exception ignored) {
                    // Try the next candidate address.
                }
            }

            byte[] buffer = new byte[4096];
            DatagramPacket response = new DatagramPacket(buffer, buffer.length);
            socket.receive(response);
            String text = new String(response.getData(), 0, response.getLength(), StandardCharsets.UTF_8);
            JSONObject json = new JSONObject(text);
            if (!"agent-codebase".equals(json.optString("service"))) return null;

            String url = json.optString("url", "");
            if (url.startsWith("http://") || url.startsWith("https://")) {
                return normalizeDiscoveredUrl(url, response.getAddress());
            }
            int port = json.optInt("port", DEFAULT_PORT);
            return "http://" + response.getAddress().getHostAddress() + ":" + port;
        } catch (Exception e) {
            return null;
        } finally {
            if (socket != null) socket.close();
        }
    }

    private static String normalizeDiscoveredUrl(String url, InetAddress sender) {
        if (sender == null) return url;
        boolean loopbackOrAny = url.contains("://127.0.0.1")
                || url.contains("://0.0.0.0")
                || url.contains("://[::1]");
        if (!loopbackOrAny) return url;

        int schemeEnd = url.indexOf("://") + 3;
        int slash = url.indexOf('/', schemeEnd);
        int hostEnd = slash >= 0 ? slash : url.length();
        int colon = url.indexOf(':', schemeEnd);
        String portPart = (colon >= schemeEnd && colon < hostEnd) ? url.substring(colon, hostEnd) : "";
        String rest = slash >= 0 ? url.substring(slash) : "";
        return url.substring(0, schemeEnd) + sender.getHostAddress() + portPart + rest;
    }

    private String subnetBroadcastAddress() {
        try {
            WifiManager wifi = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
            if (wifi == null) return null;
            DhcpInfo dhcp = wifi.getDhcpInfo();
            if (dhcp == null || dhcp.netmask == 0) return null;
            int broadcast = (dhcp.ipAddress & dhcp.netmask) | (~dhcp.netmask);
            byte[] bytes = new byte[]{
                    (byte) (broadcast & 0xff),
                    (byte) ((broadcast >> 8) & 0xff),
                    (byte) ((broadcast >> 16) & 0xff),
                    (byte) ((broadcast >> 24) & 0xff)};
            return InetAddress.getByAddress(bytes).getHostAddress();
        } catch (Exception e) {
            return null;
        }
    }

    private void connect() {
        final String base = baseUrl();
        getSharedPreferences("agent_codebase", MODE_PRIVATE)
                .edit().putString("server_url", base).apply();
        setStatus("Connecting to " + base + " ...");
        new Thread(() -> {
            try {
                JSONObject health = httpGet(base + "/api/health");
                JSONArray agents = httpGetArray(base + "/api/agents");
                agentIds.clear();
                agentLabels.clear();
                for (int i = 0; i < agents.length(); i++) {
                    JSONObject a = agents.getJSONObject(i);
                    agentIds.add(a.getString("id"));
                    agentLabels.add(a.getString("id") + " — " + a.optString("title", "") + " (" + a.optString("access", "") + ")");
                }
                final int agentCount = health.optInt("agent_count", agents.length());
                runOnUiThread(() -> {
                    agentList.setAdapter(new ArrayAdapter<>(MainActivity.this,
                            android.R.layout.simple_list_item_1, agentLabels));
                    setStatus("Connected to this agent at " + base + " — " + agentCount
                            + " agents (service=" + health.optString("service", "agent-codebase")
                            + ", health ok=" + health.optBoolean("ok") + ")");
                });
            } catch (Exception e) {
                setStatus("Connect failed: " + e.getMessage()
                        + " — start the server with `python3 agent_codebase.py serve` on the same Wi-Fi, or enter its URL manually.");
            }
        }).start();
    }

    private void runSelected() {
        if (selectedId == null) {
            setStatus("Select an agent from the list first.");
            return;
        }
        final String base = baseUrl();
        final String id = selectedId;
        setLog("Starting " + id + " ...");
        new Thread(() -> {
            try {
                JSONObject body = new JSONObject().put("id", id);
                JSONObject started = httpPost(base + "/api/run", body);
                String job = started.getString("job");
                setStatus("Job " + job + " running: " + id);
                for (int i = 0; i < 450; i++) {
                    JSONObject st = httpGet(base + "/api/jobs/" + job);
                    setLog("[" + id + "] status=" + st.optString("status")
                            + " exit=" + st.optInt("exit_code", -999) + "\n\n"
                            + st.optString("output", ""));
                    if ("done".equals(st.optString("status"))) {
                        setStatus("Done: " + id + " exit=" + st.optInt("exit_code", -999));
                        return;
                    }
                    Thread.sleep(2000);
                }
                setStatus("Timed out waiting for job " + job + " (check server logs).");
            } catch (Exception e) {
                setStatus("Run failed: " + e.getMessage());
            }
        }).start();
    }

    private static String readBody(HttpURLConnection conn) throws Exception {
        int code = conn.getResponseCode();
        BufferedReader br = new BufferedReader(new InputStreamReader(
                code >= 400 ? conn.getErrorStream() : conn.getInputStream(), StandardCharsets.UTF_8));
        StringBuilder sb = new StringBuilder();
        String line;
        while ((line = br.readLine()) != null) sb.append(line).append("\n");
        br.close();
        if (code >= 400) throw new Exception("HTTP " + code + ": " + sb.toString().trim());
        return sb.toString();
    }

    private static JSONObject httpGet(String url) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
        conn.setConnectTimeout(10000);
        conn.setReadTimeout(15000);
        return new JSONObject(readBody(conn));
    }

    private static JSONArray httpGetArray(String url) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
        conn.setConnectTimeout(10000);
        conn.setReadTimeout(15000);
        return new JSONArray(readBody(conn));
    }

    private static JSONObject httpPost(String url, JSONObject payload) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
        conn.setRequestMethod("POST");
        conn.setRequestProperty("Content-Type", "application/json");
        conn.setConnectTimeout(10000);
        conn.setReadTimeout(15000);
        OutputStream os = conn.getOutputStream();
        os.write(payload.toString().getBytes(StandardCharsets.UTF_8));
        os.close();
        return new JSONObject(readBody(conn));
    }
}
