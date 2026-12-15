package com.agentcodebase.app;

import android.app.Activity;
import android.content.SharedPreferences;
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
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;

/**
 * Agent Codebase client.
 *
 * Connects to agent_server.py (this workspace): enter the server URL
 * (emulator default http://10.0.2.2:8765 reaches the host machine),
 * tap Connect to list agents, tap an agent, tap Run, and watch the job
 * log poll in here. The server is unauthenticated by design — trusted
 * networks only (see agent_server.py).
 */
public class MainActivity extends Activity {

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
        connectBtn.setText("Connect");
        root.addView(connectBtn);

        statusView = new TextView(this);
        statusView.setText("Not connected. Start agent_server.py on the host, then Connect.");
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

        connectBtn.setOnClickListener(v -> connect());
        runBtn.setOnClickListener(v -> runSelected());
        agentList.setOnItemClickListener((AdapterView<?> parent, View view, int pos, long id) -> {
            selectedId = agentIds.get(pos);
            selectedView.setText("Selected: " + selectedId);
        });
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
                runOnUiThread(() -> {
                    agentList.setAdapter(new ArrayAdapter<>(MainActivity.this,
                            android.R.layout.simple_list_item_1, agentLabels));
                    setStatus("Connected: " + health.optInt("agents", agents.length()) + " agents (health ok=" + health.optBoolean("ok") + ")");
                });
            } catch (Exception e) {
                setStatus("Connect failed: " + e.getMessage());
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
