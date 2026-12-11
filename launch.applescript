on run
set res to POSIX path of (path to resource "server.py")
set logfile to quoted form of (POSIX path of (path to library folder from user domain) & "Logs/cutdesk.log")
do shell script "export PATH='/opt/homebrew/bin:/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS:/usr/bin:/bin'; if ! curl -fsS http://127.0.0.1:18743/ >/dev/null; then nohup python3 " & quoted form of res & " >>" & logfile & " 2>&1 </dev/null & fi; for i in 1 2 3 4 5 6 7 8 9 10; do curl -fsS http://127.0.0.1:18743/ >/dev/null && break; sleep .3; done; open -na 'Google Chrome' --args --app=http://127.0.0.1:18743/"
end run
