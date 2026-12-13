# Testing the app on an Android phone

How to run LaMP's app on your own Android phone, from Linux, macOS or Windows, against a LaMP server on your computer. This is the cross-testing pass (build plan 9.5). Allow about 30 minutes for the first setup, and 2 minutes after that.

Everything here runs in **test mode**:
- Applink is mocked: every code is `123456`, and no real SMS or charge is ever sent.
- The AI answers from recordings, so no OpenAI calls are made.
- The data sits in a throwaway database on your computer.

Use made-up figures only, never a real shop's or family's.

## 1. What you need, once

| | Linux | macOS | Windows |
|---|---|---|---|
| **Flutter 3.50.1** (the version CI uses) | [docs.flutter.dev/install](https://docs.flutter.dev/install), or `git clone https://github.com/flutter/flutter.git -b 3.50.1` | the same | the same; add `flutter\bin` to PATH |
| **Android SDK** (adb, build tools) | Android Studio, then SDK Manager | Android Studio | Android Studio |
| **Java 17 or later** | comes with Android Studio | the same | the same |
| **Python 3.12 or later** | your package manager | [python.org](https://www.python.org/downloads/) or Homebrew | [python.org](https://www.python.org/downloads/) (tick "Add to PATH") |
| **Git** | your package manager | Xcode tools (`xcode-select --install`) | [git-scm.com](https://git-scm.com/download/win) |

Then:
- Run `flutter doctor`. "Android toolchain" must be ticked, and `flutter doctor --android-licenses` accepts the licences.
- Clone the repo. It is private for now, so you need to be added to `arifinrafi89/LaMP`.

**The phone:**
- Android 7 or later.
- Wireless debugging needs Android 11 or later. Older phones can use a USB cable.
- Turn on **Developer options**: Settings → About phone → tap **Build number** 7 times.

## 2. Start the server (keep this window open)

From the repo's top folder:

| Linux, macOS | Windows (PowerShell) |
|---|---|
| `scripts/phone-test/start-server.sh` | `powershell -ExecutionPolicy Bypass -File scripts\phone-test\start-server.ps1` |

- **The first run** sets up its own Python packages in `.phone-test/`, which takes a few minutes.
- **When it's ready**, it prints `LaMP server on http://127.0.0.1:8000`, the sign-in code and the demo shop's code.
- **For an empty database**, add `--fresh` (Windows: `-Fresh`).

It listens on your computer only (127.0.0.1). The phone reaches it through the adb connection (step 4), so it is never open to your Wi-Fi and you don't need a firewall rule.

## 3. Connect the phone

**Wireless (Android 11 or later). The phone and the computer must be on the same Wi-Fi.**
1. On the phone: Developer options → **Wireless debugging** → turn it on.
2. Tap **Pair device with pairing code**. It shows an address like `192.168.1.5:37123` and a 6-digit code.
3. On the computer, run the pairing command with them. The code works once and expires in about a minute:
   ```bash
   adb pair 192.168.1.5:37123 123456
   ```
4. Back on the Wireless debugging screen, read **IP address & port**. It is a different port from the pairing one. Then run:
   ```bash
   adb connect 192.168.1.5:41234
   ```
5. Run `adb devices`. The phone should be listed as `device`.

Pairing is needed once per computer. After that, steps 4 and 5 are enough. The port changes each time Wireless debugging is turned on.

**With a USB cable:**
1. Developer options → **USB debugging** → turn it on.
2. Plug the phone in and accept "Allow USB debugging" on its screen.
3. Run `adb devices` to check it's listed.

Where adb is, if it isn't on your PATH:
- **Linux:** `~/Android/Sdk/platform-tools/adb`
- **macOS:** `~/Library/Android/sdk/platform-tools/adb`
- **Windows:** `%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe`

## 4. Run the app on the phone (a second window)

| Linux, macOS | Windows (PowerShell) |
|---|---|
| `scripts/phone-test/run-on-phone.sh` | `powershell -ExecutionPolicy Bypass -File scripts\phone-test\run-on-phone.ps1` |

The script:
- finds the phone;
- runs `adb reverse tcp:8000 tcp:8000`, so the phone's 127.0.0.1:8000 reaches your computer;
- builds a debug build that talks to `http://127.0.0.1:8000/api/v1`, installs it and starts it.

The first build takes several minutes. With more than one phone connected, pass its id from `adb devices` (Windows: `-Device <id>`).

While `flutter run` is open:
- `r` reloads the app with your code changes;
- `R` restarts it;
- `q` quits.

The app stays installed after you quit. It needs the server running, and `adb reverse` again after the phone reconnects, so run the script again each time.

Debug builds are allowed plain `http://` to 127.0.0.1, localhost and the emulator's 10.0.2.2 only (`android/app/src/debug/res/xml/network_security_config.xml`). Release builds stay HTTPS-only.

## 5. What to test

**Sign-in and phone numbers.**
- Use any made-up 11-digit Banglalink number, such as `019` and 8 digits. The code is always `123456`.
- **The last two digits pick the mock's behaviour.** Endings `20`–`99` take the normal path. To test the error screens on purpose:

| Ends in | What happens |
|---|---|
| `01` | the first code is refused as wrong, the next right one works |
| `02` | the code has expired |
| `03` | not enough balance when buying the credit record |
| `04` | the credit record's charge fails |
| `05` | the charge times out, then goes through |
| `06` | the number isn't allowed (every call refused) |
| `07` | LaMP Plus waits for Banglalink, then starts |
| `08` | Applink is busy twice, then works |
| `09` | Plus starts, then renewal fails (Plus is blocked) |

**A new shop, end to end:**
1. Sign in, accept the terms, and set up the shop: suppliers, opening cash, stock, expenses.
2. **Today:** cash now, and anything short.
3. **Scan** any bill photo. In test mode the AI doesn't read it: every scan gives the same example draft. So check the flow, not the reading:
   - the photo uploads;
   - the rows can be checked and corrected;
   - confirming records the bill once;
   - after 10 scans in a month, the free plan says so.
4. **Stock:** batches and expiry.
5. **Customers:** add a card with an amount. Read the join text it gives. Record a sale and a payment, and set a plan of 1, 2 or 4 parts.
6. **LaMP Plus:** agree to the price, then type `123456`. Cash, Plan, Approvals and Ask should unlock.
7. **Credit record:** the free preview, then buy it (`123456`). Share it with one lender, and open the link.
8. **Settings:** language Bangla and English (digits should switch too), devices, report a problem, and sign out.

**The demo shop and the family's phone:**
1. Sign out, or use a fresh install.
2. On the welcome screen, tick the terms, then tap **Open the demo shop** and enter the code the server printed (`lamp-demo`). A wrong code should say so.
3. You are in Green Life Pharmacy, the demo shop with made-up figures.
4. **More → the drawn phone:** it plays a family texting 21213. Text `LAMP` and a card code from Customers, then `LAMP`, `LAMP STOP` and `LAMP HELP`. Set a plan for that card in Customers, and the plan SMS arrives in the thread.
5. Check every message shows the shop's name and amounts only: never a customer's name or a medicine.

A shop you sign up yourself is a normal shop and has no drawn phone.

**Things that should hold everywhere:**
- **A weak network:** turn on airplane mode mid-way. The app shows its saved screens and says it's offline. Nothing is recorded twice when the network comes back.
- **Small and large text:** Settings → Display → font size.
- **Rotation, and back and home buttons:** nothing is lost.

## 6. Reporting what you find

One GitHub issue per bug in `arifinrafi89/LaMP` (plan 9.5). Include:
- the steps;
- what you expected and what happened;
- a screenshot, with nothing real in it;
- the phone model and Android version;
- your computer's OS;
- a label, P0, P1 or P2:
  - **P0** breaks a main flow, or a security or privacy rule (for example, a name or medicine in an SMS);
  - **P1** is wrong but has a way round;
  - **P2** is cosmetic.

## When something goes wrong

| What you see | What to do |
|---|---|
| `adb devices` shows nothing | Turn wireless debugging off and on, then `adb connect` with the new port. For USB, try another cable and accept the prompt on the phone |
| `unauthorized` next to the phone | Accept the prompt on the phone; if there is none, Developer options → Revoke USB debugging authorisations, then reconnect |
| `adb pair` fails | The code expired (about a minute): tap Pair again. Check both are on the same Wi-Fi, with no guest network or VPN |
| The app says it can't reach the server | Is `start-server` still running? Run `run-on-phone` again, which redoes `adb reverse` |
| Gradle: "Toolchain installation … does not provide the required capabilities: [JAVA_COMPILER]" | Your Java is a runtime without a compiler, as Fedora's default `java-*-openjdk` is. Point Flutter at a full JDK: `flutter config --jdk-dir "<Android Studio>/jbr"` (Android Studio's own), or a JDK 17 or later from your package manager (`java-21-openjdk-devel`) or IntelliJ's `~/.jdks/` |
| "Insecure HTTP is not allowed" | It's a release build. Use the script, which makes a debug build |
| `flutter` says the SDK version doesn't match | Use Flutter 3.50.1: `flutter --version` |
| Port 8000 is taken | Linux and macOS: `PORT=8010 scripts/phone-test/start-server.sh`, and the same `PORT=8010` for `run-on-phone.sh`. Windows: add `-Port 8010` to both |
| Windows: "running scripts is disabled" | Use the `powershell -ExecutionPolicy Bypass -File …` form above |
| You need a clean start | `start-server` with `--fresh` (Windows: `-Fresh`), and on the phone: Settings → Apps → LaMP → Storage → Clear data |
