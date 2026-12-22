PURRDESK - LOCAL AGENT AND PROJECT COMMAND DESK
================================================

WHAT IS IT FOR?
Purrdesk brings code projects, markdown/Obsidian notes (your vault) and terminal/AI
sessions (PowerShell, Claude Code, etc.) into one desktop window.
All data stays on your computer (127.0.0.1); nothing is sent outside.

INSTALLATION (ONE CLICK)
1. Double-click "Purrdesk-Setup-<version>.exe". No internet is needed (Python is bundled).
   If Windows SmartScreen ("Windows protected your PC") appears:
   click "More info", then "Run anyway".
   (Purrdesk is not code-signed; the warning is normal and the code runs locally only.)
   - No administrator rights are needed; no terminal window opens.
   - Default install folder: "%USERPROFILE%\Purrdesk" (or the existing Masa install
     folder; your data and settings stay in place).
   - If Purrdesk (or the old Masa) is running, setup closes it first.
   - If setup is interrupted (power loss, shutdown), run the same exe again:
     it continues where it left off. Steps: <install folder>\data\kurulum\durum.json
2. The vault, code folder and Claude Code / Antigravity setup are asked on
   Purrdesk's first launch screen.

FIRST LAUNCH
- Windows SmartScreen may warn again on first launch: "More info" -> "Run anyway".
- On first launch, preparation can take up to 30 seconds; wait for "Purrdesk starting...",
  and if an error appears, press "Try again".
- Click the "Purrdesk" shortcut created on your Desktop or Start Menu.
- The background service (daemon) starts automatically and the window opens.
- When you close the window, the app can keep running in the system tray;
  to quit completely, right-click the Purrdesk icon in the system tray and choose Quit.
- To uninstall: Settings > Apps > Installed apps > Purrdesk > Uninstall.
  (The uninstaller NEVER touches your vault or code folders.)

KNOWN LIMITS
- Only Windows 10 / Windows 11 is supported.
- Tools such as Claude Code (claude) and Antigravity (agy) are installed separately;
  even without them, the normal PowerShell terminal and vault features work.
- This is an early test release.
