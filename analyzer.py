"""BriefReady rule-based analyzer.

Every Confirmed/Unclear finding is a literal substring of the client's request
(start/end offsets are returned). Anything not found in the text is reported as
Missing or "To be confirmed" - nothing is invented.
"""
import re

I = re.I
# Split into clauses at . ; ! ? newlines, commas, and the words "and/with/but".
CLAUSE = re.compile(r"(?:(?!\s+(?:and|with|but)\s+|,(?!\d)|[;!?\n]|\.(?:\s|$))[\s\S])+", I)
LEAD = re.compile(r"[\s\-*•]*(?:(?:and|with|but|also|plus)\s+)?", I)
HEDGE = re.compile(r"\b(?:maybe|might|perhaps|possibly|probably|not sure|something like|similar to|ideally|if possible|would be nice|nice to have|tbd|kind of|sort of|etc|or so)\b", I)
DEV = re.compile(r"\b(?:you|developer|freelancer)\b|\bplease\b", I)

CATS = [
    ("Deadline", r"\b(?:deadline|due|launch\w*\s+(?:on|by)|by\s+(?:the\s+)?(?:end\s+of\s+)?(?:\d+|(?:mon|tue|wed|thu|fri|sat|sun|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*|next|this|tomorrow)|within\s+\d+|in\s+\d+\s+(?:day|week|month)s?|\d+\s*(?:day|week|month)s?)\b"),
    ("Budget", r"(?:[$₹€£]\s?\d|\b(?:budget|usd|inr|eur)\b)"),
    ("Responsibility", r"\b(?:(?:i|we|client)(?:\s+will|'ll|\s+can|\s+shall)|(?:you|developer|freelancer)\s+(?:will|should|must|need to|have to)|please\s+(?:handle|take care|send|provide)|provided by|(?:i|we)\s+(?:already\s+)?have\s+(?:a\s+|the\s+|our\s+)?(?:logo|content|brand\w*|images?|photos?|copy|text|domain|hosting|designs?))\b"),
    ("Constraint", r"\b(?:react|wordpress|shopify|wix|webflow|django|laravel|node|python|php|figma|aws|vercel|hosting|wcag|gdpr|accessib\w*|browsers?)\b"),
    ("Feature", r"\b(?:log\s?in|sign[- ]?up|register|authentication|payments?|checkout|cart|search|filters?|admin|contact form|forms?|blog|chat|notifications?|booking|appointments?|newsletter|analytics|multi-?lingual|languages?|cms|upload|export|api|integrations?|seo|responsive|mobile[- ]friendly|dark mode|emails?|invoices?|inventory|user accounts?|profiles?|online ordering|orders?)\b"),
    ("Deliverable", r"\b(?:web\s?site|web app|apps?|application|landing page|portal|platform|store|e-?commerce|shop|logo|mockups?|prototype|designs?|pages?|software|system|tool|plugin|chatbot|dashboard|reports?|documentation)\b"),
]
CAT_NAMES = {c for c, _ in CATS}

VAGUE = [
    (r"modern", "Subjective style; it means different things to different people.", "What does “{t}” look like to you? Can you share 2–3 websites you like?"),
    (r"easy to use|easy|simple", "Simple for whom? It does not limit scope or effort.", "What should stay “{t}”: the design, the features or how it is operated?"),
    (r"user[- ]friendly|intuitive", "No testable definition of ease of use.", "Who will use it, and what should they be able to do easily?"),
    (r"quickly|quick|fast|speedy", "No measurable speed or time target.", "What is the target for “{t}” (a delivery date or page-load time)?"),
    (r"asap|as soon as possible|urgently|urgent|soon", "Not a real deadline; urgency differs per person.", "What exact date should this be finished by?"),
    (r"professional|polished|premium", "Subjective quality bar with no examples.", "What does “{t}” mean for your brand? Any examples?"),
    (r"clean|nice|beautiful|attractive|sleek|elegant|good|great", "Subjective and cannot be tested.", "Can you describe or show what “{t}” means to you?"),
    (r"scalable|robust|secure|seamless|flexible|reliable", "Technical quality with no measurable target.", "What specific need sits behind “{t}” (traffic, security standard, integrations)?"),
    (r"some|a few|several|many|lots of", "Unspecified quantity.", "Exactly how many (or which ones) does “{t}” refer to?"),
]
VAGUE_RX = [(re.compile(r"\b(?:%s)\b" % p, I), why, ask) for p, why, ask in VAGUE]

# (topic, category-name OR regex over the whole text, priority, question)
CHECKS = [
    ("Deliverables", "Deliverable", "high", "What exactly should be delivered (e.g. website, app, design files)?"),
    ("Features", "Feature", "high", "Which features or functions are required?"),
    ("Deadline", "Deadline", "high", "What is the deadline or target launch date?"),
    ("Budget", "Budget", "high", "What is the budget or budget range?"),
    ("Tech / platform", "Constraint", "medium", "Are there required platforms, tools or technologies?"),
    ("Target audience", r"audience|customers?|visitors?|target market|students?|patients?", "medium", "Who is the target audience?"),
    ("Content & assets", r"content|copy|images?|photos?|logo|brand|text", "medium", "Who provides content, images and branding, and by when?"),
    ("Revisions", r"revision|round|feedback|changes|iteration", "low", "How many revision rounds are included?"),
    ("Hosting & support", r"hosting|domain|maintenance|support|after launch", "low", "Who handles hosting, domain and post-launch support?"),
    ("Approvals", r"approv|sign[- ]?off|decision|stakeholder|point of contact", "low", "Who approves deliverables and gives feedback?"),
]
PREFIX = {"Deliverable": "Deliver", "Feature": "Implement", "Deadline": "Meet deadline", "Constraint": "Follow constraint", "Budget": "Work within budget"}
RANK = {"high": 0, "medium": 1, "low": 2}


def u16(text, i):
    """Python index -> UTF-16 index, so offsets match JavaScript string slicing."""
    return len(text[:i].encode("utf-16-le")) // 2


def analyze(text):
    findings, vague, seen = [], [], set()

    def add(status, cat, quote, s, e, note=""):
        findings.append({"id": f"f{len(findings) + 1}", "status": status, "category": cat, "quote": quote,
                         "start": u16(text, s), "end": u16(text, e), "note": note})

    for m in CLAUSE.finditer(text):
        raw = m.group()
        lead = LEAD.match(raw).end()
        quote = raw[lead:].rstrip()
        if len(quote) < 3:
            continue
        s = m.start() + lead
        e = s + len(quote)
        cat = next((c for c, p in CATS if re.search(p, quote, I)), None)
        hedge = HEDGE.search(quote)
        if cat or hedge:
            add("unclear" if hedge else "confirmed", cat or "General", quote, s, e,
                f"Hedged wording (“{hedge.group()}”): confirm whether this is required." if hedge else "")
        for rx, why, ask in VAGUE_RX:
            for vm in rx.finditer(quote):
                term = vm.group().lower()
                if (term, s) in seen:
                    continue
                seen.add((term, s))
                add("unclear", "Vague term", quote, s, e, f"“{term}”: {why}")
                vague.append({"term": term, "reason": why, "quote": quote, "ask": ask.format(t=term)})

    cats = {f["category"] for f in findings}
    missing = [{"topic": t, "priority": p, "question": q} for t, key, p, q in CHECKS
               if not (key in cats if key in CAT_NAMES else re.search(key, text, I))]
    for i, mi in enumerate(missing):
        findings.append({"id": f"m{i + 1}", "status": "missing", "category": mi["topic"], "quote": None,
                         "start": None, "end": None, "note": mi["question"]})

    ok = [f for f in findings if f["status"] == "confirmed"]
    uniq_vague = list({v["term"]: v for v in vague}.values())

    qs = [{"priority": m["priority"], "text": m["question"]} for m in missing]
    qs += [{"priority": "medium", "text": v["ask"]} for v in uniq_vague]
    qs += [{"priority": "medium", "text": f'You wrote "{f["quote"]}" — is this required, optional or out of scope?'}
           for f in findings if f["status"] == "unclear" and f["category"] != "Vague term"]
    qs.sort(key=lambda q: RANK[q["priority"]])

    return {
        "original": text,
        "findings": findings,
        "vague": vague,
        "brief": build_brief(ok, missing, uniq_vague),
        "checklist": [f'{PREFIX[f["category"]]}: {f["quote"]}' for f in ok if f["category"] in PREFIX],
        "questions": qs,
    }


def build_brief(ok, missing, vague):
    def by(*c):
        return [f["quote"] for f in ok if f["category"] in c]

    def bullets(items):
        return "\n".join(f'- "{x}"' for x in items) if items else "- To be confirmed"

    resp = [f["quote"] for f in ok if f["category"] == "Responsibility"]
    dev = [q for q in resp if DEV.search(q)]
    client = [q for q in resp if not DEV.search(q)]
    deliv = by("Deliverable")
    overview = "Client request: " + "; ".join(f'"{x}"' for x in deliv) if deliv else "To be confirmed"
    reqs = "\n".join(f'- [{f["category"]}] "{f["quote"]}"' for f in ok) or "- To be confirmed"
    open_items = [f"- {m['topic']}: To be confirmed" for m in missing] + \
                 [f'- Meaning of "{v["term"]}": To be confirmed' for v in vague]
    return f"""# Project Brief

## Project overview
{overview}

## Confirmed requirements
{reqs}

## Deliverables
{bullets(deliv)}

## Features
{bullets(by("Feature"))}

## Constraints and budget
{bullets(by("Constraint", "Budget"))}

## Timeline
{bullets(by("Deadline"))}

## Responsibilities
Client:
{bullets(client)}

Developer:
{bullets(dev)}

## Open items
{chr(10).join(open_items) or "- None identified"}

## Definition of done
- All confirmed deliverables and features above are completed.
- All "To be confirmed" items are resolved with the client in writing.
- Client acceptance criteria: To be confirmed
"""
