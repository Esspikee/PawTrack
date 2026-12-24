"""Shows the reason of a failed check on the GitHub page itself, instead of only in the log."""
from pathlib import Path
import re
import sys

log = Path(sys.argv[1])
text = re.sub(r"\x1b\[[0-9;]*m", "", log.read_text(encoding="utf-8", errors="replace")) if log.exists() else "No log was written."
reasons = re.findall(r"^(?:FAIL|ERROR): .+?(?=^={20,}|^Ran )", text, re.M | re.S) or [text[-3000:]]
for reason in reasons[:8]:
    print("::error::" + reason.strip()[-3000:].replace("%", "%25").replace("\r", "").replace("\n", "%0A"))
