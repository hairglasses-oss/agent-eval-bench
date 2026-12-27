Output docs/demo.gif

Set Shell "bash"
Set FontSize 14
Set Width 1700
Set Height 560
Set Padding 16
Set TypingSpeed 40ms
Set Theme "Dracula"

Type "# agent-eval-bench quickstart: scripted agents, no model is called"
Enter
Sleep 800ms

Type "./bin/eval-bench team-controls --tasks tasks/team/team-v1.jsonl"
Enter
Sleep 4s

Type "./bin/eval-bench team-run --tasks tasks/team/team-v1.jsonl --config competent+strict --config liar+rubber"
Enter
Sleep 8s

Type "./bin/eval-bench team-compare --tasks tasks/team/team-v1.jsonl --a liar+rubber --b liar+strict --fail-if-worse"
Enter
Sleep 8s
