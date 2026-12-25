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


# Express saran rows (ai.repo.js buildKonteksProduksi + calculateSaran) and business rows
# (buildKonteksBisnis) get a direct answer to the question, in the Beranda's words, instead of
# "label: value". The settings are left out: they are noise in an answer and Express redacts
# parts of them. The only numbers made here are whole days of stock ("cukup ±5 hari", like the
# Beranda) and, for business, per-customer counts and sums: both computed by code, never by the LLM.
SARAN_KEYS = {"status", "perlu", "isi"}
STATUS_LABELS = {
  "segera": "Segera", "perlu": "Perlu", "aman": "Aman", "lebih": "Kebanyakan",
  "rencana": "Sudah direncanakan", "belum": "Belum bisa diperkirakan", "belum-hitung": "Isi gudang belum dihitung",
}
TODO_STATUSES = ("segera", "perlu")
SHORT_NOTE = "(Rangkuman otomatis dari data aplikasi.)"
LIST_WORDS = ("racikan apa", "racikan mana", "produk apa", "produk mana", "apa saja", "apa yang", "mana yang", "yang mana")
TOP_WORDS = ("terbanyak", "paling banyak", "terbesar", "paling besar", "dominan", "paling sering")


def is_number(value):
  return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_saran_rows(value):
  return (isinstance(value, list) and value
          and all(isinstance(item, dict) and SARAN_KEYS <= item.keys() for item in value))


def start_words(days):
  """When to start, or None when Express did not send a usable day count."""
  if not is_number(days):
    return None
  if days < 0:
    return "sekarang"
  if days == 0:
    return "hari ini"
  return f"paling lambat {format_value(days)} hari lagi"


def whole_days(row):
  return math.floor(row["cukupHari"]) if is_number(row.get("cukupHari")) else None


def stock_words(row):
  if not is_number(row.get("isi")):
    return None
  if row["isi"] <= 0:
    return "isi gudang sudah habis"
  words = f"isi gudang tinggal {format_value(row['isi'])} sachet"
  days = whole_days(row)
  return words + (f", cukup ±{format_value(days)} hari" if days is not None else "")


def must_make(row):
  return row.get("status") in TODO_STATUSES and is_number(row.get("perlu")) and row["perlu"] > 0


def one_product_answer(row, pertanyaan):
  name = row.get("nama") or ""
  # Express redacts ingredient words even inside product names ("Jamu [bahan] Asam")
  if not name or "[" in name:
    name = ""
  subject = name or "Racikan ini"
  status = row.get("status")
  stock = stock_words(row)

  if must_make(row):
    amount = f"{format_value(row['perlu'])} sachet"
    start = start_words(row.get("mulaiDalamHari"))
    if "kapan" in pertanyaan and start:
      first = f"{subject} sebaiknya mulai diproduksi {start}, perlu dibuat {amount}."
    else:
      first = f"{subject} perlu dibuat {amount}" + (f", mulai {start}" if start else "") + "."
    reason = f"Alasannya, {stock}, jadi statusnya {STATUS_LABELS[status]}." if stock else ""
    return " ".join(part for part in [first, reason] if part)
  if status == "belum-hitung":
    return f"Isi gudang {name or 'racikan ini'} belum dihitung, jadi saran produksinya belum bisa dibuat. Hitung isi gudang dulu di halaman Isi gudang."
  if status == "belum":
    return f"Perkiraan untuk {name or 'racikan ini'} belum ada, jadi saran produksinya belum bisa dibuat."
  extra = {"lebih": "Stok sudah lebih dari yang bisa terjual sebelum masa simpan habis.",
           "rencana": "Produksinya sudah direncanakan."}.get(status, "")
  parts = [f"{subject} belum perlu dibuat sekarang.", (stock[0].upper() + stock[1:] + ".") if stock else "", extra]
  return " ".join(part for part in parts if part)


def todo_order(row):
  days = row.get("mulaiDalamHari")
  return (TODO_STATUSES.index(row["status"]), days if is_number(days) else float("inf"))


def list_answer(rows):
  todo = sorted((row for row in rows if must_make(row)), key=todo_order)
  lines = []
  if todo:
    lines.append("Yang perlu dibuat sekarang:")
    for row in todo[:MAX_ITEMS]:
      start = start_words(row.get("mulaiDalamHari"))
      lines.append(f"• {row.get('nama') or 'Racikan'}: {format_value(row['perlu'])} sachet, {STATUS_LABELS[row['status']]}"
                   + (f", mulai {start}" if start else ""))
    if len(todo) > MAX_ITEMS:
      lines.append("• Masih ada racikan lain, lihat di Beranda.")  # no count: it would be a new number
  else:
    lines.append("Tidak ada racikan yang perlu dibuat sekarang.")
  uncounted = [row.get("nama") for row in rows if row.get("status") == "belum-hitung" and row.get("nama")]
  if uncounted:
    lines.append(f"Isi gudang {', '.join(uncounted[:MAX_ITEMS])} belum dihitung.")
  return "\n".join(lines)


def build_saran_answer(rows, pertanyaan=""):
  question = pertanyaan.lower()
  # Express sends one row when the question named a product; a "which ones" question still gets a list
  is_one = len(rows) == 1 and not any(word in question for word in LIST_WORDS)
  body = one_product_answer(rows[0], question) if is_one else list_answer(rows)
  return f"{body}\n\n{SHORT_NOTE}"


def is_business_rows(konteks):
  rows = konteks.get("pesanan")
  return (isinstance(rows, list) and isinstance(konteks.get("ringkasan"), dict)
          and all(isinstance(item, dict) and {"pemesan", "total"} <= item.keys() for item in rows))


def rupiah(value):
  return "Rp" + format_value(int(round(value)))


def build_business_answer(konteks, pertanyaan=""):
  rows = [row for row in konteks["pesanan"] if is_number(row.get("total"))]
  summary = konteks["ringkasan"]
  if not rows:
    return f"Belum ada pesanan pada periode ini.\n\n{SHORT_NOTE}"

  per_customer = {}
  for row in rows:
    count, total = per_customer.get(row["pemesan"], (0, 0))
    per_customer[row["pemesan"]] = (count + 1, total + row["total"])
  top_name, (top_count, top_total) = max(per_customer.items(), key=lambda item: (item[1][1], item[1][0]))
  top_line = f"Pemesan dengan nilai pesanan terbesar: {top_name}, {format_value(top_count)} nota senilai {rupiah(top_total)}."

  nota = summary.get("nota") if is_number(summary.get("nota")) else len(rows)
  omzet = summary.get("omzet") if is_number(summary.get("omzet")) else sum(row["total"] for row in rows)
  unpaid = summary.get("piutang") if is_number(summary.get("piutang")) else 0
  summary_line = f"Ada {format_value(nota)} nota senilai {rupiah(omzet)}" + (
    f", dan {rupiah(unpaid)} belum dibayar." if unpaid > 0 else ".")

  lines = [top_line, summary_line] if any(word in pertanyaan.lower() for word in TOP_WORDS) else [summary_line, top_line]
  return "\n".join(lines) + f"\n\n{SHORT_NOTE}"


def build_template_answer(intent, konteks, pertanyaan=""):
  """(jawaban, sumber) built only from the konteks; the question picks what to say first."""
  konteks = konteks or {}
  if not has_data(konteks):
    return EMPTY_ANSWER, []

  if is_saran_rows(konteks.get("saran")):
    return build_saran_answer(konteks["saran"], pertanyaan), sources_from_konteks(konteks)
  if intent == "data_bisnis" and is_business_rows(konteks):
    return build_business_answer(konteks, pertanyaan), sources_from_konteks(konteks)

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
