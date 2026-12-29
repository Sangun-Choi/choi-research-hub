# 사용법: MODEL=<모델 id> bash run_isolated.sh 작업폴더 < 지시문
# 작성 대화의 기록, CLAUDE.md, memory, skill, MCP 없이 새 세션을 띄움. 작업 폴더의 파일만 읽게 하고, 실행 기록은 작업폴더.jsonl에 저장함.
W=$(realpath "$1") || exit 1
B=$(command -v claude || ls -d ~/.vscode-server/extensions/anthropic.claude-code-*/resources/native-binary/claude | sort -V | tail -1)
cd "$W" || exit 1
env $(env | grep -oE '^(CLAUDE[A-Z_]*|AI_AGENT)=' | sed 's/=$//; s/^/-u /') CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 \
  "$B" -p --safe-mode --restricted --strict-mcp-config --tools "Read,Write,Glob" --permission-mode acceptEdits \
  --permission-prompts none ${MODEL:+--model "$MODEL"} --output-format stream-json --verbose > "$W.jsonl"
