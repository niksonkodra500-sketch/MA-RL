# Agent Codebase Android app

Real compiled Android APK (`agent-codebase.apk`) that connects to `agent_server.py` in the workspace root. It lists the registered agents, starts one as a server job, and polls the job output.

## Install

1. Copy `agent-codebase.apk` to the phone/emulator.
2. Sideload it (Android may ask you to allow installs from the file manager/browser used).
3. Package: `com.agentcodebase.app`
4. Version: `1.0` (`versionCode=1`)
5. Minimum Android SDK: 24 · Target SDK: 34

The APK is debug-signed with `android-app/debug.keystore` for local sideloading. Verification output from the final build:

```text
Verified using v2 scheme (APK Signature Scheme v2): true
Verified using v3 scheme (APK Signature Scheme v3): true
Number of signers: 1
```

## Connect flow

Start the server on the machine that owns this workspace:

```bash
python3 agent_codebase.py serve
# equivalent: python3 agent_server.py --port 8765
```

Then in the app:

- **Android emulator:** leave the default URL as `http://10.0.2.2:8765` and tap **Connect**. (`10.0.2.2` is the emulator's alias for the host machine.)
- **Physical phone:** keep phone and computer on the same trusted Wi-Fi/LAN, find the computer's LAN IP, and enter `http://<computer-lan-ip>:8765`, then tap **Connect**.
- Select an agent, tap **Run selected agent**, and read the job log in the app.

API used by the app:

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Server health + agent ids |
| `GET /api/agents` | List registry entries and access levels |
| `POST /api/run` with `{"id":"alpha-stealth"}` | Start a local agent job |
| `GET /api/jobs/<job-id>` | Poll status/exit code/output |

## Security boundary

The server has **no authentication** and executes only allowlisted local registry agents. Run it only on a trusted LAN/emulator/tailnet. Anyone who can reach the port can start those local jobs. External study/install codebases are listed but are not executed by the server.

## Rebuild from source

Requirements: JDK 17+, `zip`, Android SDK platform `android-34`, and build-tools `34.0.0`.

```bash
export ANDROID_SDK_ROOT=/path/to/android-sdk
bash android-app/build_apk.sh
```

The script compiles the framework-only Java app with `javac`, dexes it with `d8`, packages resources/manifest with `aapt2`, aligns with `zipalign`, signs with `apksigner`, and verifies the result.

Source files:

- `app/src/main/java/com/agentcodebase/app/MainActivity.java`
- `app/src/main/AndroidManifest.xml`
- `build_apk.sh`
- `../agent_server.py`
