#!/usr/bin/env python3
"""فحص تشابه مقال جديد مع مقالات مدونة SOLO المنشورة.

القاعدة: لا يُنشر مقال تزيد نسبة تشابهه عن 50% مع أي مقال موجود.

الاستخدام:
    python3 tools/check_similarity.py articles/my-new-article/index.html
    python3 tools/check_similarity.py path/to/draft.html --threshold 50

الخروج: 0 إن مرّ الفحص، 1 إن تجاوز التشابه الحد مع أي مقال.
المكتبة القياسية فقط، بلا أي اعتماديات خارجية.
"""
import argparse
import html
import re
import sys
from pathlib import Path

SHINGLE_SIZE = 5  # خمس كلمات متتالية = بصمة نصية


def extract_text(path: Path) -> str:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    if path.suffix.lower() in {".html", ".htm"}:
        # المحتوى الرئيسي فقط إن وجد، حتى لا تُحسب القوائم والتذييل
        m = re.search(r"<article[^>]*>(.*?)</article>", raw, re.S | re.I)
        body = m.group(1) if m else raw
        body = re.sub(r"<script.*?</script>|<style.*?</style>", " ", body, flags=re.S | re.I)
        body = re.sub(r"<[^>]+>", " ", body)
        raw = html.unescape(body)
    return raw


def normalize(text: str) -> list[str]:
    text = text.lower()
    # توحيد صور الحروف العربية الشائعة وحذف التشكيل
    text = re.sub(r"[\u064b-\u0652\u0640]", "", text)
    text = text.replace("إ", "ا").replace("أ", "ا").replace("آ", "ا")
    text = text.replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    words = re.findall(r"[^\W_]+", text, flags=re.UNICODE)
    return words


def shingles(words: list[str], size: int = SHINGLE_SIZE) -> set[tuple]:
    if len(words) < size:
        return {tuple(words)} if words else set()
    return {tuple(words[i:i + size]) for i in range(len(words) - size + 1)}


def similarity(a: set, b: set) -> float:
    """تشابه جاكارد بين مجموعتي البصمات، كنسبة مئوية."""
    if not a or not b:
        return 0.0
    return 100.0 * len(a & b) / len(a | b)


def main() -> int:
    ap = argparse.ArgumentParser(description="فحص تشابه مقال مع مقالات المدونة المنشورة")
    ap.add_argument("candidate", help="مسار المقال الجديد (HTML أو نص)")
    ap.add_argument("--threshold", type=float, default=50.0,
                    help="الحد الأقصى المسموح للتشابه بالنسبة المئوية (افتراضي 50)")
    ap.add_argument("--articles-dir", default=None,
                    help="مجلد المقالات المنشورة (افتراضي: articles/ بجانب جذر المستودع)")
    args = ap.parse_args()

    candidate = Path(args.candidate).resolve()
    if not candidate.is_file():
        print(f"خطأ: الملف غير موجود: {candidate}")
        return 2

    repo_root = Path(__file__).resolve().parent.parent
    articles_dir = Path(args.articles_dir).resolve() if args.articles_dir else repo_root / "articles"
    if not articles_dir.is_dir():
        print(f"خطأ: مجلد المقالات غير موجود: {articles_dir}")
        return 2

    cand_shingles = shingles(normalize(extract_text(candidate)))
    if not cand_shingles:
        print("خطأ: لم يُستخرج نص من المقال المرشح.")
        return 2

    results = []
    for existing in sorted(articles_dir.glob("*/index.html")):
        if existing.resolve() == candidate:
            continue  # لا تقارن المقال بنفسه
        other = shingles(normalize(extract_text(existing)))
        results.append((similarity(cand_shingles, other), existing.parent.name))

    if not results:
        print("لا مقالات منشورة للمقارنة بعد. الفحص ناجح.")
        return 0

    results.sort(reverse=True)
    print(f"المقال المرشح: {candidate.name} — قورن مع {len(results)} مقالاً منشوراً")
    print("أعلى نسب التشابه:")
    for pct, slug in results[:5]:
        print(f"  {pct:5.1f}%  articles/{slug}/")

    worst_pct, worst_slug = results[0]
    if worst_pct > args.threshold:
        print(f"\nمرفوض: التشابه {worst_pct:.1f}% مع articles/{worst_slug}/ "
              f"يتجاوز الحد {args.threshold:.0f}%.")
        print("أعد كتابة المقال بزاوية ومحتوى مختلفين فعلاً، أو حدّث المقال الأصلي بدل نشر مكرر.")
        return 1
    print(f"\nناجح: أعلى تشابه {worst_pct:.1f}% مع articles/{worst_slug}/ "
          f"وهو ضمن الحد {args.threshold:.0f}%.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
