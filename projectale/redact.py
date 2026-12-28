"""Hide secrets before session text is sent to a model.

This is a safety net based on patterns, not a guarantee.
"""
import codecs
import json
import re
from pathlib import Path

HIDDEN = "[HIDDEN]"

PATTERNS = [
    # PEM keys, and PGP ones ("PRIVATE KEY BLOCK")
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----.*?"
               r"(-----END [A-Z ]*PRIVATE KEY(?: BLOCK)?-----|\Z)", re.DOTALL),
    re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"),                  # OpenAI, Anthropic
    re.compile(r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}"),     # Stripe
    re.compile(r"\bhf_[A-Za-z0-9]{30,}"),                      # Hugging Face
    # Kaggle, Groq, Replicate, Vercel, Supabase, Notion, Linear, Figma, Shopify, webhook secrets,
    # Google OAuth, Docker, PlanetScale, DigitalOcean
    re.compile(r"\b(?:KGAT_|gsk_|r8_|vcp_|sbp_|sb_secret_|ntn_|lin_api_|figd_|shp(?:at|ca|pa|ss)_"
               r"|whsec_|GOCSPX-|dckr_pat_|pscale_(?:tkn|pw)_|do[opr]_v1_)[A-Za-z0-9_\-]{20,}"),
    re.compile(r"\b(?:xai-|pplx-|tvly-(?:dev-|prod-)?)[A-Za-z0-9]{20,}"),  # xAI, Perplexity, Tavily
    re.compile(r"\bpypi-AgE[A-Za-z0-9_\-]{20,}"),             # PyPI
    re.compile(r"\bSG\.[A-Za-z0-9_\-]{16,}\.[A-Za-z0-9_\-]{16,}"),  # SendGrid
    re.compile(r"\bya29\.[A-Za-z0-9_\-]{20,}"),              # Google access token
    re.compile(r"(?<![\w/:])1//0[A-Za-z0-9_\-]{30,}"),       # Google refresh token
    re.compile(r"\bdapi[0-9a-f]{32}\b"),                     # Databricks
    re.compile(r"\bpat[A-Za-z0-9]{14}\.[0-9a-f]{64}\b"),     # Airtable
    re.compile(r"\bxapp-[A-Za-z0-9\-]{20,}"),                # Slack app
    re.compile(r"(?<=hooks\.slack\.com/services/)[A-Za-z0-9/]{20,}"),
    re.compile(r"(?<=/api/webhooks/)\d+/[A-Za-z0-9_\-]{30,}"),  # Discord
    re.compile(r"\bAGE-SECRET-KEY-1[A-Z0-9]{40,}"),
    re.compile(r"(?<=authtoken )[A-Za-z0-9_\-]{20,}"),       # ngrok
    re.compile(r"\bnpm_[A-Za-z0-9]{30,}"),                     # npm
    re.compile(r"\bgl(?:pat|dt|rt|ptt|cbt|soat)-[A-Za-z0-9_\-]{20,}"),  # GitLab
    # Sentry, Heroku, Vault, New Relic, Postman, Fly.io, LangSmith, Yandex, VK
    re.compile(r"\b(?:sntry[su]_|HRKU-|hv[sb]\.|NRAK-|PMAK-|fm[12]_|lsv2_(?:pt|sk)_|AQVN|y[0-3]_"
               r"|vk1\.a\.)[A-Za-z0-9_+/=\-]{20,}"),
    re.compile(r"\bATATT3[A-Za-z0-9_=\-]{30,}"),              # Atlassian
    re.compile(r"\bdp\.(?:pt|st|ct|sa)\.[A-Za-z0-9._\-]{20,}"),  # Doppler
    re.compile(r"\bre_[A-Za-z0-9]{6,12}_[A-Za-z0-9]{16,}"),   # Resend
    re.compile(r"\bSK[0-9a-f]{32}\b"),                       # Twilio
    re.compile(r"(?i)(?<=\baws)[^\n]{0,40}?(?<![a-z0-9/+])[a-z0-9/+]{40}(?![a-z0-9/+])"),
    re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}"),  # GitHub
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bA[KS]IA[0-9A-Z]{16}\b"),                      # AWS
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),                 # Google
    re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"),           # Slack
    re.compile(r"\b\d{8,10}:[A-Za-z0-9_\-]{35}\b"),           # Telegram bot
    re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),  # JWT
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{16,}"),
    re.compile(r"(?i)\bbasic\s+[A-Za-z0-9+/]{12,}={0,2}"),     # Authorization: Basic user:password
    re.compile(r"[\w.+\-]{1,64}@[\w\-]{1,63}(?:\.[\w\-]{1,63})*\.[^\W\d_]{2,63}"),  # emails,
    # but not a package with its version: vue@3.4.1
    # Phone numbers: +49 30 901820, 8 (700) 123-45-67
    re.compile(r"(?<![\w+.])\+\d{1,3}[ \-]?(?:\(\d{2,5}\)|\d{2,5})(?:[ \-]?\d{2,4}){2,4}"
               r"(?![\w.]?\d)"),
    re.compile(r"(?<![\w+.])8[ \-]\(?\d{3}\)?[ \-]\d{3}[ \-]\d{2}[ \-]\d{2}(?![\w.]?\d)"),
]
# user:password@host inside a URL
URL_PASSWORD = re.compile(r"(://[^/\s:@]{0,100}:)[^/\s]{1,200}(@)")
# token@host: nothing but a long name of letters and digits before the host
URL_TOKEN = re.compile(r"(://)(?=[^/\s:@]*\d)[A-Za-z0-9_\-]{20,200}(@)")
# curl -u user:password, mysql -pPASSWORD, sshpass -p PASSWORD, --password PASSWORD
COMMAND_PASSWORD = [re.compile(r"((?:\s-u|--user)\s+[^\s:]+:)\S+"),
                    re.compile(r"(\b(?:mysql|mysqldump|mysqladmin)\b[^\n]{0,200}?\s-p)(?=\S)[^\s-]\S*"),
                    re.compile(r"(\b(?:sshpass|docker login|podman login)\b[^\n]{0,200}?\s-p\s*)"
                               r"[^\s-]\S*"),
                    re.compile(r"(?i)(\s--[a-z\-]{0,30}(?:password|passwd|token|secret|api-?key)\s+)"
                               r"[^\s-]\S{5,}"),
                    # Whole headers: a session cookie or a scheme other than Bearer and Basic
                    re.compile(r"(?i)(\bcookie:\s*)[^\n\"'=]{1,60}=[^\n\"']{6,}"),
                    re.compile(r"(?i)(\bauthorization[\"']?\s*[:=]\s*[\"']?(?:[a-z]+\s+)?)"
                               r"[^\s\"']{12,}")]
# The name of a secret, then what separates it from its value: PASSWORD=, "api_key": , 'pass' => ,
# define('DB_PASSWORD', ...
# It starts at the word itself: trying every letter before it as a start made this the slowest part.
WORD = (r"""(?:password|passwd|(?<![a-z])pass(?![a-z])|secret"""
       # not a limit: max_tokens = 200000
       r"""|token(?!s["']?\s*[:=]\s*[\d_]{1,9}(?![\w.\-]))"""
       r"""|(?:api|access|account|auth|encryption|signing|master|private)[_\-]?key|credential"""
       # not the shell's own PWD=/a/folder
       r"""|(?<![a-z])pwd(?=["']?\s*[:=]\s*["']?[^/~$\s"']))"""
       r"""[A-Z0-9_\-]{0,40}""")
NAME = "(?i)(" + WORD
# also os.environ["TOKEN"] = , password := , password: string =
# After "," no next name (type: "password", id: "x"); on the next line only a quoted value or one
# that stands there alone: "if not token:" is followed by code.
KEY = NAME + (r"""["']?\]?\s*(?::\s*(?:str|string)\s*=|:=|[:=]|=>"""
              r"""|(?<=["']),(?![ \t]*(?:\n|["']?\w+["']?\s*[:=])))"""
              r"""(?:[ \t]*(?!\s)|\s*(?=["']|[^\s"'=(]+[ \t]*(?:\n|$)))"""
              r"""(?:[|>][+-]?\s*\n\s*)?""")
# A default for a missing setting: SECRET = process.env.SECRET || "...", get("KEY", "...")
DEFAULT = re.compile(NAME + r"""["']?\s*[:=][^\n"']{1,80}(?:["'][^"'\n]{1,60}["'][)\]]*\s*)?"""
                     r"""(?:,|\|\||\?\?|\bor\b)\s*(["']))[^"'\n]{6,}(?=\2)""")
TAG = re.compile(NAME + r"""(?:\s[^<>\n]{0,80})?>)(?!\{)[^<>\s]{6,}(?=</)""")
# A quoted value may have spaces: hide all of it.
QUOTED_ASSIGNMENT = re.compile(KEY + r"""(["']))[^"'\n]{6,}(?=\2)""")
# Not a secret but code: the next line after "if not token:", a setting read from the environment,
# the name of a type, another variable (self.token) and, after "= " (.env files have no space
# there), a call. Hidden, they looked to the model like a key in the code.
CODE = (r"""(?!(?:return|continue)\b"""
        r"""|(?:os\.(?:environ|getenv)|process\.env|import\.meta\.env)\b"""
        r"""|(?:(?:string|boolean|number|optional\[\w+\]|secretstr)\??"""
        r"""|(?:[a-z_]+\.)+(?:password|passwd|token|secret|[a-z_]*key)"""
        r"""|(?:api|access|auth|secret|max)_?(?:key|tokens?))(?=[\s,;)}\]|=]|$)"""
        r"""|(?<==[ ])(?:await[ ])?[a-z_]{2,}(?:\.[a-z_]{2,})*"""
        r"""\((?:["'\[{]|[a-z_.]+,[ ]|(?:[a-z_.]*|\d{1,3})\)(?=[\s.,;)]|$)))""")
# token = create("..."): a value with a digit in the call, but not the name of a setting (AUTH0_KEY)
CALLED = re.compile(NAME + r"""\s*[:=]\s*[\w.]{1,60}\(\s*(["']))(?!(?-i:[A-Z][A-Z0-9_]*)["'])"""
                    r"""(?=[^\s"']*\d)(?=[^\s"']*[a-z])[^\s"']{6,}(?=\2)""")
ASSIGNMENT = re.compile(KEY + r"""["']?)""" + CODE + r"""[^\s"',;]{6,}""")
# Only a space before the value: ENV API_TOKEN ... in a Dockerfile, setx API_TOKEN ..., and
# storePassword "..." in Gradle, there with a digit, since a label may stand in the quotes too
SPACED = [re.compile(r"(?im)(^[ \t]*(?:env|arg|setx|set[ \t]+-\w+)[ \t]+[A-Z0-9_]{0,40}?"
                     + WORD + r"""[ \t]+["']?)[^\s"'=]{6,}"""),
          re.compile(NAME + r"""[ \t]+(["']))(?=[^"'\n]*\d)[^\s"']{6,}(?=\2)""")]
# "my password is ...", "пароль: ..."
SAID_PASSWORD = re.compile(r"(?i)(\b(?:password|пароль)\s*(?:\sis|\sэто|:)\s*)" + CODE
                           + r"[^\s\"',;]{6,}")
# "password for the db: ...", "пароль - ...", "my password ...": here only letters with digits,
# since ordinary words follow too ("пароль - минимум восемь знаков")
SAID_LOOSELY = re.compile(r"(?i)(\b(?:password|passwd|пароль|токен)(?:\s+[^\W\d_]{1,15}){0,3}"
                          r"\s*[:=—–-]?\s+)"
                          r"(?=[^\s\"',;]*\d)(?=[^\s\"',;]*[^\W\d_])[^\s\"',;]{8,}")


NOTEBOOK = ".ipynb"
MAX_NOTEBOOK = 20_000_000  # bytes: the pictures drawn by the code are kept in the same file


def read_text(path: Path) -> str:
    """A file as plain text. Windows PowerShell writes UTF-16: read as UTF-8 it has a zero byte
    after every letter, and no rule below would find a password in it."""
    data = path.read_bytes()
    utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    text = data.decode("utf-16" if utf16 else "utf-8-sig", errors="replace")
    if path.suffix.lower() == NOTEBOOK:
        text = _notebook_code(text)
    return text.replace("\0", "").replace("\r\n", "\n").replace("\r", "\n")


def _notebook_code(text: str) -> str:
    """The code cells of a Jupyter notebook. The notes and the results, which can hold anybody's
    data, are left out. Empty if it is not a notebook in Python."""
    try:
        data = json.loads(text)
        language = data["metadata"].get("language_info", {}).get("name", "python")
        cells = [cell["source"] for cell in data["cells"] if cell["cell_type"] == "code"]
        return "\n\n".join(map("".join, cells)) if "python" in language.lower() else ""
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return ""


def redact(text: str) -> str:
    text = URL_PASSWORD.sub(rf"\1{HIDDEN}\2", text)
    text = URL_TOKEN.sub(rf"\1{HIDDEN}\2", text)
    for pattern in PATTERNS:
        text = pattern.sub(HIDDEN, text)
    for pattern in COMMAND_PASSWORD:
        text = pattern.sub(rf"\1{HIDDEN}", text)
    text = DEFAULT.sub(rf"\1{HIDDEN}", text)
    text = TAG.sub(rf"\1{HIDDEN}", text)
    text = QUOTED_ASSIGNMENT.sub(rf"\1{HIDDEN}", text)
    text = CALLED.sub(rf"\1{HIDDEN}", text)
    text = ASSIGNMENT.sub(rf"\1{HIDDEN}", text)
    for pattern in SPACED:
        text = pattern.sub(rf"\1{HIDDEN}", text)
    text = SAID_PASSWORD.sub(rf"\1{HIDDEN}", text)
    return SAID_LOOSELY.sub(rf"\1{HIDDEN}", text)


MARGIN = 2000  # characters redacted past a cut, so a secret across the cut is still seen whole


def redact_start(text: str, size: int, shape=lambda part: part) -> str:
    """The redacted start of text, to be cut at size: redacting a whole big file or session is slow.
    Hidden secrets shrink the text, so the window grows until a margin of redacted text is left past
    the cut; a secret cut at the window's end then never reaches what is shown. shape (dropping
    lines, joining whitespace) is applied before the margin is measured."""
    window = size + MARGIN
    while True:
        part = shape(redact(text[:window]))
        if window >= len(text) or len(part) >= size + MARGIN:
            return part
        window *= 2


def has_private_key(text: str) -> bool:
    """A window inside a key block misses its first line, so such text is redacted whole."""
    return "PRIVATE KEY-----" in text or "PRIVATE KEY BLOCK-----" in text


def redact_window(text: str, start: int, size: int) -> str:
    """The redacted text from start, to be cut at size. The lines just before the window are
    redacted with it and then dropped, since a key name there can make the next line a secret."""
    before = text.rfind("\n", 0, max(0, start - MARGIN)) + 1
    skip = text.count("\n", before, start)
    return redact_start(text[before:], size, lambda part: part.split("\n", skip)[-1])
