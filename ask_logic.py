import logging

from answer_templates import build_template_answer, has_data, sources_from_konteks
from ask_llm import AiError, AiQuotaError
from grounding import find_foreign_numbers
from konteks_policy import filter_konteks
from prompts import build_messages, build_retry_messages

# Exact text from docs/rencana-teknis.md A.10
REFUSAL_TEXT = ("Maaf, saya hanya bisa membantu soal perkiraan pesanan, isi gudang, rencana produksi, "
                "resep, penjualan dan tagihan, serta cara memakai aplikasi Boja Factory.")

GUIDE_NOT_FOUND_TEXT = ("Maaf, saya belum menemukan panduan yang menjawab pertanyaan ini. "
                        "Coba cek halaman Cara mencoba di aplikasi atau tanyakan ke tim.")
GUIDE_PASSAGES = 3

logger = logging.getLogger(__name__)

DATA_INTENTS = ("data_produksi", "data_perkiraan", "data_bisnis", "cara_sop")


def make_result(intent, skor, jawaban, sumber, status, model, template_guard=False):
  """template_guard is true only when the number check threw the LLM answer away,
  not when the LLM was simply down or the question needed no LLM."""
  return {"intent": intent, "skor": skor, "jawaban": jawaban, "sumber": sumber, "status": status,
          "model": model, "template_guard": template_guard}


def find_passages(search_guide, pertanyaan):
  try:
    return search_guide(pertanyaan, GUIDE_PASSAGES)
  except Exception:
    # A broken index must not break /ask. Log the type only: never the question.
    logger.warning("guide search failed", exc_info=False)
    return []


def answer_question(pertanyaan, halaman, intent, konteks, call_llm, skor=None, search_guide=None):
  """The answer for one question. The intent comes from Express: it is never classified again.

  call_llm(messages) -> LlmAnswer, or raises AiError / AiQuotaError / AiTimeoutError.
  It is a parameter so tests can use a fake and never reach a real LLM.
  search_guide(question, k) -> [{judul, isi, skor}] finds guide passages for cara_sop when Express
  did not send any (rag.py). Nothing found means "belum tahu": the LLM is not called.

  Returns a dict shaped like the A.10 response. Raises:
    AiQuotaError   quota is out (always, even when a template exists: Express decides)
    AiTimeoutError / AiError   the LLM failed AND the konteks has no data for a template
  """
  if intent == "luar":
    return make_result(intent, skor, REFUSAL_TEXT, [], "ditolak", None)
  if intent not in DATA_INTENTS:
    raise ValueError(f"/ask does not answer intent {intent!r}")  # data_resep is answered by Express

  # Only this intent's fields are used: for the prompt, the template, the sources and the number check
  konteks = filter_konteks(intent, konteks)
  if intent == "cara_sop" and not has_data(konteks.get("potongan")) and search_guide is not None:
    passages = find_passages(search_guide, pertanyaan)
    if not passages:
      return make_result(intent, skor, GUIDE_NOT_FOUND_TEXT, [], "template", "template")
    konteks = {"potongan": [{"judul": p["judul"], "isi": p["isi"]} for p in passages]}

  def template_result(guard=False):
    jawaban, sumber = build_template_answer(intent, konteks, pertanyaan)
    return make_result(intent, skor, jawaban, sumber, "template", "template", guard)

  def llm_result(answer):
    return make_result(intent, skor, answer.text, sources_from_konteks(konteks), "ok", answer.model)

  messages = build_messages(pertanyaan, halaman, konteks, intent)
  try:
    first = call_llm(messages)
    foreign = find_foreign_numbers(first.text, konteks)
    if not foreign and first.text.strip():
      return llm_result(first)

    # One more try, with the bad numbers named. After that, trust only the template.
    second = call_llm(build_retry_messages(messages, first.text, foreign))
    if not find_foreign_numbers(second.text, konteks) and second.text.strip():
      return llm_result(second)
    return template_result(guard=True)
  except AiQuotaError:
    raise
  except AiError:
    if has_data(konteks):
      return template_result()
    raise
