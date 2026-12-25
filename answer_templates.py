import math
import re
from decimal import Decimal

# Fallback answers built from the konteks alone, with no LLM. Every value printed here
# comes from the konteks, so these answers always pass find_foreign_numbers(). The one exception
# is the saran template, which prints days of stock as whole days, like the Beranda does.
#
# The inside of each konteks field is decided by Express (it is the JSON of the existing
# endpoints), so the templates describe it generically: "label: value, label: value".
# Tahap K can replace this with one tidy template per intent once the shapes are fixed.

SECTION_TITLES = {
  "saran": "Saran produksi",
  "hitung": "Hasil hitung",
  "pengaturan": "Pengaturan",
  "perkiraan": "Perkiraan",
  "faktor": "Faktor perkiraan",
  "polaPemesan": "Pola pemesan",
  "ringkasan": "Ringkasan",
  "pesanan": "Pesanan",
}

# Names shown in "sumber", the same style as the mockup ("saran-produksi", "pengaturan")
SOURCE_NAMES = {
  "saran": "saran-produksi",
  "hitung": "hitung-produksi",
  "pengaturan": "pengaturan",
  "perkiraan": "perkiraan",
  "faktor": "perkiraan",
  "polaPemesan": "pola-pemesan",
  "ringkasan": "laporan",
  "pesanan": "pesanan",
}

HEADERS = {
  "data_produksi": "Ini data produksi yang tercatat di aplikasi:",
  "data_perkiraan": "Ini perkiraan yang tercatat di aplikasi:",
  "data_bisnis": "Ini rekap yang tercatat di aplikasi:",
  "cara_sop": "Ini panduan yang paling dekat dengan pertanyaanmu:",
}
FOOTER = "Catatan: ini rangkuman otomatis dari data aplikasi, karena Tanya AI belum bisa merangkai jawaban."
EMPTY_ANSWER = "Maaf, data untuk pertanyaan ini belum tersedia di aplikasi."

MAX_LINES = 12   # a long list is cut here, the full data stays in the app
MAX_ITEMS = 5    # per list
MAX_TEXT = 200   # per text value


def has_data(value):
  """True if there is at least one real value somewhere inside. 0 and False count as data."""
  if value is None or value == "" or value == [] or value == {}:
    return False
  if isinstance(value, dict):
    return any(has_data(item) for item in value.values())
  if isinstance(value, (list, tuple)):
    return any(has_data(item) for item in value)
  return True


def is_scalar(value):
  return not isinstance(value, (dict, list, tuple))


def humanize(key):
  """"polaPemesan" / "total_bahan" -> "pola pemesan" / "total bahan"."""
  words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(key)).replace("_", " ").replace("-", " ")
  return words.strip().lower()


def format_value(value):
  """Numbers the Indonesian way: 2500 -> "2.500", 2.25 -> "2,25". Text is cut when long."""
  if isinstance(value, bool):
    return "ya" if value else "tidak"
  if isinstance(value, int):
    return f"{value:,}".replace(",", ".")
  if isinstance(value, float):
    whole, _, fraction = format(Decimal(str(value)), "f").partition(".")
    fraction = fraction.rstrip("0")
    return f"{int(whole):,}".replace(",", ".") + ("," + fraction if fraction else "")
  text = str(value)
  return text if len(text) <= MAX_TEXT else text[:MAX_TEXT].rstrip() + "..."


PASSAGE_LIMIT = 300


def tidy_passage(text, limit=PASSAGE_LIMIT):
  """A guide passage as plain sentences: no markdown marks, cut at a sentence end when too long."""
  pieces = []
  for line in str(text).replace("**", "").splitlines():
    line = line.strip()
    if not line:
      continue
    is_heading = line.startswith("#")
    line = re.sub(r"^(#+|[-*•])\s*", "", line)
    if is_heading and line and line[-1] not in ".!?:":
      line += "."
    pieces.append(line)
  clean = " ".join(" ".join(pieces).split())
  if len(clean) <= limit:
    return clean
  cut = max(clean.rfind(". ", 0, limit), clean.rfind("! ", 0, limit), clean.rfind("? ", 0, limit))
  if cut > 0:
    return clean[:cut + 1]
  return clean[:limit].rsplit(" ", 1)[0].rstrip() + "..."


def collect_lines(label, value, lines):
  if len(lines) >= MAX_LINES or not has_data(value):
    return

  if isinstance(value, dict):
    scalars = [f"{humanize(key)} {format_value(item)}" for key, item in value.items()
               if is_scalar(item) and has_data(item)]
    if scalars:
      lines.append(f"{label}: " + ", ".join(scalars))
    for key, item in value.items():
      if not is_scalar(item):
        collect_lines(f"{label}, {humanize(key)}", item, lines)
  elif isinstance(value, (list, tuple)):
    for item in value[:MAX_ITEMS]:
      collect_lines(label, item, lines)
    if len(value) > MAX_ITEMS:
      lines.append(f"{label}: masih ada yang lain, lihat di aplikasi")  # no count: it would be a new number
  else:
    lines.append(f"{label}: {format_value(value)}")


def sources_from_konteks(konteks):
  """Which data the answer is based on: derived from the konteks, never written by the LLM."""
  sources = []
  for key, value in (konteks or {}).items():
    if not has_data(value):
      continue
    if key == "potongan":
      names = [item.get("judul") for item in value if isinstance(item, dict) and item.get("judul")]
    else:
      names = [SOURCE_NAMES.get(key, key)]
    for name in names:
      if name not in sources:
        sources.append(name)
  return sources


# Express saran rows (ai.repo.js buildKonteksProduksi + calculateSaran) get one sentence per
# product, the same words as the Beranda, instead of "label: value". The settings are left out:
# they are noise in an answer and Express redacts parts of them.
SARAN_KEYS = {"status", "perlu", "isi"}
STATUS_LABELS = {
  "segera": "Segera dibuat", "perlu": "Perlu dibuat", "aman": "Aman", "lebih": "Kebanyakan",
  "rencana": "Sudah direncanakan", "belum": "Belum bisa diperkirakan", "belum-hitung": "Isi gudang belum dihitung",
}
STATUS_ORDER = ["segera", "perlu", "belum-hitung", "belum", "rencana", "aman", "lebih"]
SARAN_HEADER = "Ini saran produksi yang tercatat di aplikasi:"


def is_saran_rows(value):
  return (isinstance(value, list) and value
          and all(isinstance(item, dict) and SARAN_KEYS <= item.keys() for item in value))


def start_phrase(days):
  if not isinstance(days, (int, float)):
    return ""
  if days < 0:
    return ", sebaiknya mulai sekarang"
  if days == 0:
    return ", mulai hari ini"
  return f", mulai paling lambat {format_value(days)} hari lagi"


def saran_sentence(row, show_name):
  status = row.get("status")
  parts = [STATUS_LABELS.get(status, str(status))]
  if status not in ("belum", "belum-hitung") and isinstance(row.get("isi"), (int, float)):
    stock = f"Isi gudang {format_value(row['isi'])} sachet"
    if isinstance(row.get("cukupHari"), (int, float)):
      # whole days like the Beranda ("cukup ±8 hari"): the one number derived here
      stock += f", cukup ±{format_value(math.floor(row['cukupHari']))} hari"
    parts.append(stock)
  if status in ("segera", "perlu") and isinstance(row.get("perlu"), (int, float)) and row["perlu"] > 0:
    parts.append(f"perlu dibuat {format_value(row['perlu'])} sachet{start_phrase(row.get('mulaiDalamHari'))}")
  elif status in ("aman", "rencana", "lebih"):
    parts.append("Belum perlu dibuat")
  sentence = ". ".join(part[0].upper() + part[1:] if i else part for i, part in enumerate(parts)) + "."
  name = row.get("nama")
  # Express redacts ingredient words even inside product names ("Jamu [bahan] Asam") and already
  # starts the answer with the real name when one product was asked about.
  if show_name and name:
    return f"{name}: {sentence}"
  return sentence


def build_saran_answer(rows):
  ordered = sorted(rows, key=lambda r: STATUS_ORDER.index(r["status"]) if r.get("status") in STATUS_ORDER else len(STATUS_ORDER))
  single = len(rows) == 1
  show_name = not (single and "[" in str(rows[0].get("nama", "")))
  lines = [f"• {saran_sentence(r, show_name)}" for r in ordered[:MAX_ITEMS]]
  if len(rows) > MAX_ITEMS:
    lines.append("• Masih ada racikan lain, lihat di Beranda.")  # no count: it would be a new number
  return f"{SARAN_HEADER}\n" + "\n".join(lines) + f"\n\n{FOOTER}"


def build_template_answer(intent, konteks):
  """(jawaban, sumber) built only from the konteks."""
  konteks = konteks or {}
  if not has_data(konteks):
    return EMPTY_ANSWER, []

  if is_saran_rows(konteks.get("saran")):
    return build_saran_answer(konteks["saran"]), sources_from_konteks(konteks)

  lines = []
  for key, value in konteks.items():
    if key == "potongan":
      for item in value[:MAX_ITEMS]:
        if isinstance(item, dict) and has_data(item.get("isi")):
          lines.append(f"{item.get('judul') or 'Panduan'}: {tidy_passage(item['isi'])}")
    else:
      collect_lines(SECTION_TITLES.get(key, humanize(key).capitalize()), value, lines)

  body = "\n".join(f"• {line}" for line in lines[:MAX_LINES])
  header = HEADERS.get(intent, "Ini data yang tercatat di aplikasi:")
  return f"{header}\n{body}\n\n{FOOTER}", sources_from_konteks(konteks)
