# GlideDesk

Control one desktop with speech or typed commands. Start in **Offline** mode to practice without sharing any screen content. Connect a vision model only when you want open-ended AI assistance.

![GlideDesk floating toolbar](toolbar.png)

## Start here

Extract the whole ZIP into a writable folder. Use one monitor, a normal user account, and a blank editor for the first test. The first launch installs Python dependencies in `.venv`. The black launcher window prints setup and status messages. Keep it open and use **Text** on the floating bar to enter commands. The first click on **Mic** downloads and verifies the 40 MB English speech model before listening.

### Windows 10 or 11

1. Install [Python 3.12 for Windows](https://www.python.org/downloads/windows/) (64-bit). Enable **Add Python to PATH**.
2. Double-click **Start GlideDesk.cmd** inside the extracted folder. Allow the first install to finish.
3. For voice, enable microphone access for desktop apps in Windows Settings.

To run from PowerShell in the extracted folder, use the following command.

```powershell
py -3.12 -u launch.py
```

### Ubuntu 24.04

Select **Ubuntu on Xorg** at login and enable desktop compositing. Open a terminal inside the extracted folder.

```bash
sudo apt update
sudo apt install -y python3-venv python3-dev build-essential linux-libc-dev libportaudio2 libxcb-cursor0 libxcb-xinerama0 libxkbcommon-x11-0 libgl1
bash start.sh
```

On later launches use `bash start.sh`. Setup needs internet access. Once installed, Offline text commands work without internet. For an optional advance download of the voice model, run `python3 launch.py --install-only --voice` on Linux or `py -3.12 launch.py --install-only --voice` on Windows.

## Your first minute

1. Leave **Guide** and **Offline** selected. Click **Text**, choose **circle center**, and press **Send**. A mint circle appears. Click **Stop** to clear it.
2. Open a blank Notepad or text editor. Choose **Act** and click inside the blank document. Click **Text**, enter `type Hello`, then **Send**. Leave your mouse still until the approval prompt appears. Verify the destination and click **Approve once**. The editor should receive `Hello`.
3. Switch to **Guide**, click **Mic**, wait for **Listening**, say “arrow center” and pause. The microphone turns off after one phrase. Check the transcript, then choose **Send command**, **Text** to edit, or **Cancel** to discard it. In **Act**, each desktop action still requires a separate **Approve once** click.
4. Try **Ctrl + Space** to hide or show the bar. Hiding stops work. Drag the logo or status to move the bar. Use **×** to quit.

**Emergency stop** — press **Esc twice within 450 ms** or click the red **Stop** button. Moving the mouse or pressing a key during work cancels the current job. During review you can move the mouse to the buttons. A new command starts a new job. Already dispatched input cannot be undone.

## If nothing happens

- **Only a black window appears.** Wait for the setup status to say GlideDesk is open. Initial dependency installation reports elapsed time every ten seconds. If an error appears, note the last error line before closing the window. Extract the entire ZIP into a fresh folder before trying an updated version.
- **Check responsiveness safely.** Choose **Offline** and **Guide**, leave **Mic** off, click **Text**, enter `hello`, and click **Send**. Look under the toolbar for the reply. GlideDesk displays replies on screen and does not speak them. Open-ended questions need a configured vision provider.
- **Words appear unexpectedly.** Click **Stop**. Voice recognition is a draft until you press **Send command**. If text appears in another application without an approval, quit GlideDesk immediately and keep Act disabled. Note which app received it and what you clicked just before it happened. Avoid sharing private text or credentials.

## Choose how the assistant works

| Setting | What happens |
|---|---|
| Offline | Built-in commands only. No screenshots or AI calls. |
| Guide | One click-through annotation or a short answer. Desktop actions are rejected. |
| Act | Review each input action, including clicks, typing, hotkeys, scrolling and dragging. A circle or arrow previews pointer targets. Approval expires after 20 seconds. |
| Slow / Balanced / Fast | Adjust pointer, drag and typing delays. |
| Mic | Click to interrupt a task and record one command locally. Say “stop” to discard the phrase. Listening times out after 20 seconds. Unsent drafts expire after 20 seconds. |

### Offline commands

Use the examples exactly or replace the words and numbers. Coordinates are integer pixels counted from the top left. Text is limited to 160 printable characters.

| Mode | Examples |
|---|---|
| Guide | `circle center`, `box center`, `arrow center`, `note Click here` |
| Guide with coordinates | `circle 400 300 50`, `box 200 300 400 450`, `arrow 300 300 500 400` |
| Act with pointer | `click center`, `double click 500 400`, `right click 400 350`, `move mouse 600 300` |
| Act with drag or scroll | `drag 200 400 500 400`, `scroll down 3`, `scroll left 2` |
| Act with keyboard | `type Hello`, `press ctrl+a`, `press tab` |

### Connect an AI provider

Click **Offline** on the bar. Choose a provider, check the model ID, and enter the API key in the masked field. These settings apply to this session. Never put a key in a command, chat message or source file.

- **OpenAI** uses Chat Completions with a vision-capable model and JSON mode.
- **Gemini** uses generateContent with an image and JSON responses.
- **Local server** uses an OpenAI-compatible server on loopback. For example, if you already run Ollama, pull a local vision model with `ollama pull llava`, start Ollama and enter `http://127.0.0.1:11434/v1` and `llava`. Confirm your version supports image input and JSON responses. Models vary in coordinate accuracy.

**Only enable screen sharing when you have verified zero retention**, including abuse logs and any forwarding. The checkbox records your confirmation. The app cannot enforce provider policy. OpenAI's `store=false` alone does not guarantee zero retention. Stay Offline if unsure. Hosted providers may charge for usage.

Select **Use for this session**. Start in **Guide** with “Circle the search field.” In **Act**, try “Click the blank document and type Good morning.” Inspect each proposed action before approving. The loop uses a new observation after each approved action and stops after 20 steps. A replacement command starts from the current screen.

### Privacy and limitations

- While planning, the app samples up to four screen frames per second in memory. It keeps the latest frame and sends one full-display JPEG per model decision, including visible notifications, screen dimensions, command and prior actions. Capture stops during approval and when idle. Stop cancels local requests and ignores late replies. It cannot retract data already sent.
- Audio stays local. Speech is shared in AI mode only after you send the reviewed command. GlideDesk writes no audio, frames or session logs. OS swap, crash reports and third-party systems are outside its control.
- Verify the target before every approval. Focus checks cannot detect all changes within a window. Never approve a command involving secrets, payments or irreversible changes if you are unsure. Screen text can mislead a model.
- Designed for Windows and Linux X11 with one display. Wayland, elevated apps, secure desktops and multi-monitor setups are unsupported. Try 100% scaling if coordinates drift. On X11, some synthetic events are matched by timing and position. Identical manual input can be misclassified. Some apps reject simulated keystrokes.
- If speech fails, check your default microphone and permissions. Click **Mic** to retry a missing model download. To use another Vosk model, set `VOSK_MODEL` to its extracted directory.
- If the chosen model is unavailable, enter another vision model supported by your provider. An API account and billing may be required separately from a chat subscription.

## Project layout and walkthrough

```text
GlideDesk/
├── README.md
├── toolbar.png
├── Start GlideDesk.cmd
├── start.sh
├── launch.py
├── requirements.txt
├── bar.py
├── controls.py
├── vision.py
├── actions.py
├── offline.py
├── main.py
├── media.py
├── test_glide.py
├── x11_smoke.py
└── .gitignore
```

1. **bar.py** builds the non-activating floating controls, command popup and provider settings. **controls.py** registers global hooks, tracks focus and signals cancellation.
2. **vision.py** captures frames with MSS and adapts each provider's HTTP format. Authentication and response parsing stay separate from input execution.
3. **main.py** coordinates Qt signals, the task token and per-step approval. **actions.py** validates a single flat JSON object such as `{"action":"click","x":400,"y":300}`, rejects unknown fields, and releases held keys and drag buttons on interruption. **offline.py** parses practice commands into the same format.
4. **media.py** streams 100 ms audio blocks to Vosk, updates the waveform and paints the transparent overlay.

### Developer checks

After running the launcher, use `.venv\Scripts\python.exe -m unittest -v` on Windows or `.venv/bin/python -m unittest -v` on Linux. These tests use offscreen Qt and simulated provider responses. On Ubuntu, an optional isolated desktop integration test exercises real X11 input and a loopback test server.

```bash
sudo apt install -y xvfb xfwm4 x11-utils
.venv/bin/python x11_smoke.py
```

This build was exercised on Linux X11 with a virtual display, a local HTTP test server and sample speech. Windows, a physical microphone and paid cloud inference still need device-specific verification.
