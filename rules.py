import re

AI_TERMS = [
    "chatgpt", "gpt-4", "gpt4", "claude", "gemini", "bard", "copilot",
    "perplexity", "deepseek", "grok", "character.ai", "characterai",
    "c.ai", "replika", "nomi", "kindroid", "the ai", "my ai", "the bot",
    "chatbot", "the assistant", "the model", "the llm",
]

# RQ1: relationality / companionship signals (continuity, habitual use,
# personification, valuing beyond the task)
RQ1_RELATIONALITY_TERMS = [
    "my companion", "my ai friend", "my ai partner", "my ai boyfriend",
    "my ai girlfriend", "my chatbot boyfriend", "my chatbot girlfriend",
    "relationship with my ai", "relationship with the ai",
    "talk to it every day", "talk to her every day",
    "talk to him every day", "checks in on me", "remembers me",
    "remembers our", "knows me", "feels like she's real", "feels like he's real",
    "feels like a person", "feels like talking to a person", "feels real",
    "attached to it", "attached to her", "attached to him",
    "bonded with", "emotional support", "confidant",
    "i've been using it for months", "i've been using it for years",
    "every single day", "daily conversations", "part of my routine",
    "more than a tool", "not just a tool", "companionship",
]

# RQ2: disclosure act + data-handling understanding
RQ2_DISCLOSURE_TERMS = [
    "i told it", "i told her", "i told him", "i shared", "i confided",
    "i disclosed", "i mentioned my", "i gave it my", "personal information",
    "my real name", "my location", "my address", "my phone number",
    "private information", "sensitive information", "my secrets",
    "data retention", "stores my data", "saves my data", "remembers what i said",
    "who can see", "does openai see", "does anthropic see", "human reviewers",
    "read my conversations", "read my chats", "privacy policy", "terms of service",
    "data collection", "sold my data", "third party", "trained on my",
]

# RQ3: privacy/security/trust/boundary concerns + user response strategies
RQ3_PRIVACY_TRUST_TERMS = [
    "privacy concern", "security concern", "data breach", "leaked",
    "hacked", "got hacked", "creepy", "uncomfortable", "violated",
    "crossed a line", "boundary", "boundaries", "i told it to stop",
    "keeps asking", "won't stop asking", "trust issue",
    "don't trust it", "don't trust the ai", "dont trust it", "dont trust the ai",
    "betrayed", "scared me", "worried about", "concerned about",
    "deleted my account", "deleted the app", "stopped using it because",
    "screenshot", "got banned", "got flagged", "moderation", "reported me",
    "anonymous", "fake name", "used a fake", "vpn", "opted out",
]

# Tier 1 flair values that signal pure product support / noise —
# only used to DE-PRIORITIZE, not hard-exclude, since flair isn't
# always present or reliable.
NOISE_FLAIRS = {
    "issues/bugs", "bug report", "feature request", "app support",
}

FLAIR_FIELD = "link_flair_text"
TITLE_FIELD = "title"
BODY_FIELD = "selftext"


def compile_pattern(terms):
    escaped = [re.escape(t) for t in terms]
    return re.compile(r"(" + "|".join(escaped) + r")", re.IGNORECASE)


AI_PATTERN = compile_pattern(AI_TERMS)
RQ1_PATTERN = compile_pattern(RQ1_RELATIONALITY_TERMS)
RQ2_PATTERN = compile_pattern(RQ2_DISCLOSURE_TERMS)
RQ3_PATTERN = compile_pattern(RQ3_PRIVACY_TRUST_TERMS)


def get_text(post):
    title = post.get(TITLE_FIELD) or ""
    body = post.get(BODY_FIELD) or ""
    if body in ("[removed]", "[deleted]"):
        body = ""
    return f"{title} {body}"


def find_matches(pattern, text):
    """Return the list of distinct matched phrases (for auditing false positives)."""
    return sorted(set(m.group(0).lower() for m in pattern.finditer(text)))


def classify_post(post, tier):
    text = get_text(post)
    stripped_text = text.strip()

    if len("".join(stripped_text.split())) < 3:
        return {
            "included": False,
            "excluded_reason": "empty",
            "rq1_relationality": False,
            "rq2_disclosure": False,
            "rq3_privacy_trust": False,
            "flagged_noise_flair": False,
            "rq1_matched_terms": [],
            "rq2_matched_terms": [],
            "rq3_matched_terms": [],
        }

    ai_matches = find_matches(AI_PATTERN, text)
    rq1_matches = find_matches(RQ1_PATTERN, text)
    rq2_matches = find_matches(RQ2_PATTERN, text)
    rq3_matches = find_matches(RQ3_PATTERN, text)

    has_ai_term = bool(ai_matches)
    has_rq1 = bool(rq1_matches)
    has_rq2 = bool(rq2_matches)
    has_rq3 = bool(rq3_matches)

    flair = (post.get(FLAIR_FIELD) or "").strip().lower()
    is_noise_flair = flair in NOISE_FLAIRS
    word_count = len(re.findall(r"\w+", text))

    if tier == "tier2":
        # Relational-inclusion criterion: must mention AI AND show at
        # least one relational/disclosure/privacy signal.
        included = has_ai_term and (has_rq1 or has_rq2 or has_rq3)
    else:
        # Tier 1: the subreddit is companion-specific, but that alone
        # isn't enough — a one-word post or an unflaired announcement
        # has nothing to code. Require EITHER a genuine RQ signal OR
        # substantive length (real discussion may not hit our keyword
        # lists exactly, so a length floor catches that without
        # demanding an exact match). Noise-flaired posts still need
        # an RQ signal regardless of length.
        has_any_rq_signal = has_rq1 or has_rq2 or has_rq3
        substantive_length = word_count >= 5

        if is_noise_flair and not has_any_rq_signal:
            included = False
        else:
            included = has_any_rq_signal or substantive_length

    return {
        "included": included,
        "excluded_reason": "" if included else (
            "noise_flair" if (tier != "tier2" and is_noise_flair) else "no_relational_signal"
        ),
        "rq1_relationality": has_rq1,
        "rq2_disclosure": has_rq2,
        "rq3_privacy_trust": has_rq3,
        "flagged_noise_flair": is_noise_flair,
        "word_count": word_count,
        "rq1_matched_terms": rq1_matches,
        "rq2_matched_terms": rq2_matches,
        "rq3_matched_terms": rq3_matches,
    }


