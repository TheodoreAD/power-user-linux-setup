### Writing a prompt for a built-in subagent [Claude Code]

Built-in `Plan`/`Explore` subagents don't load this file. The Bash rules always matter there, since
subagents had the worst measured `sed -n`/`cd` rates of any session, so paste this into every
`Plan`/`Explore`/`claude-code-guide` prompt: "Use Read/Grep/Glob for files, never
`cat`/`sed -n`/`grep` via Bash. One Bash command per call, no `&&`/`;` chains, no `cd` — cwd is
already the repo. Never pipe output through `| head`/`| tail`."
