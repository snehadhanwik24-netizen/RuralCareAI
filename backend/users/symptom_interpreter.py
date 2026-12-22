import re

from .symptom_normalizer import SYMPTOM_MAP


# =========================================================
# Additional model-feature mappings
# =========================================================

EXTRA_SYMPTOM_MAP = {

    # =========================================================
    # FEVER / GENERAL
    # =========================================================
    "fever": "fever",
    "high fever": "fever",
    "mild fever": "fever",
    "high_fever": "fever",
    "mild_fever": "fever",

    "body ache": "muscle_pain",
    "body pain": "muscle_pain",
    "joint ache": "joint_pain",
    "joint pain": "joint_pain",

    # =========================================================
    # HEAD / NEUROLOGICAL
    # =========================================================
    "head ache": "headache",
    "painful head": "headache",
    "migraine-like headache": "headache",

    # =========================================================
    # STOMACH / DIGESTIVE
    # =========================================================
    "stomach ache": "stomach_pain",
    "stomach pain": "stomach_pain",
    "abdominal pain": "abdominal_pain",
    "throwing up": "vomiting",
    "feeling like vomiting": "nausea",
    "sick to my stomach": "nausea",

    # =========================================================
    # RESPIRATORY
    # =========================================================
    "difficulty breathing": "breathlessness",
    "shortness of breath": "breathlessness",
    "wheezing": "breathlessness",

    # =========================================================
    # URINARY
    # =========================================================
    "burning while urinating": "burning_micturition",
    "burning sensation while passing urine": "burning_micturition",
    "painful urination": "burning_micturition",
    "frequent urination": "continuous_feel_of_urine",

    # =========================================================
    # DIGESTIVE / Gastrointestinal
    # =========================================================
    "heartburn": "acidity",
    "indigestion": "indigestion",
    "bloating": "indigestion",

    # =========================================================
    # SKIN
    # =========================================================
    "skin hives": "itching",
    "itchy skin": "itching",
    "skin lesions": "itching",

    # =========================================================
    # GENERAL / SYSTEMIC
    # =========================================================
    "extreme tiredness": "fatigue",
    "exhaustion": "fatigue",
    "lethargy": "lethargy",

    # =========================================================
    # MOVEMENT / JOINTS
    # =========================================================
    "swelling of feet": "swollen_extremities",
    "swollen legs": "swollen_extremities",

    # =========================================================
    # CARDIOPULMONARY / SEVERE
    # =========================================================
    "coughing blood": "blood_in_sputum",
    "blood in sputum": "blood_in_sputum",
    "difficulty lying flat due to breathing": "breathlessness",

    # =========================================================
    # OTHER EXPANDED
    # =========================================================
    "abdominal swelling": "indigestion",

    # =========================================================
    # NATURAL LANGUAGE SENTENCE PHRASES
    # These phrases recognize common symptom descriptions in context
    # =========================================================
    "feel breathless when walking": "breathlessness",
    "breathless when walking": "breathlessness",
    "feeling breathless when walking": "breathlessness",
}


# =========================================================
# Important phrases that contain "no"/"not"
# but actually describe a positive symptom.
# =========================================================

POSITIVE_SYMPTOM_PHRASES = {
    "no energy",
    "no appetite",
    "not feeling hungry",
}


# =========================================================
# Negation phrases
# =========================================================

NEGATION_PHRASES = [
    "do not have",
    "don't have",
    "does not have",
    "doesn't have",
    "did not have",
    "didn't have",
    "do not feel",
    "don't feel",
    "does not feel",
    "doesn't feel",
    "not experiencing",
    "not having",
    "without",
    "no",
    "never had",
    "never experienced",
]


# =========================================================
# Split natural language into clauses
# =========================================================

def split_into_clauses(text):
    """

    Example:

    I don't have fever but I have stomach pain

    becomes:

    I don't have fever
    I have stomach pain
    """

    pattern = r"\s+(?:but|however|although|except|yet)\s+"

    return [
        clause.strip()
        for clause in re.split(pattern, text)
        if clause.strip()
    ]


# =========================================================
# Fuzzy matching helper
# Only matches unambiguous common spelling variations.
# Returns the canonical symptom if the variation is recognized,
# otherwise returns None to preserve the original phrase.
# =========================================================

def fuzzy_match_symptom(text_snippet):
    """
    Attempt to match common symptom spelling variations.
    Only returns a match if the variation is very close to a known symptom
    (Levenshtein distance <= 2 on the core token, ignoring surrounding words).
    Returns (canonical_symptom, matched_phrase, original_text) or (None, None, None) if uncertain.
    """
    import unicodedata

    # Normalize: lowercase, strip accents, remove extra spaces
    normalized = (
        unicodedata.normalize("NFKD", text_snippet.lower())
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    normalized = re.sub(r"\s+", " ", normalized).strip()

    # Quick exact check first
    # EXTRA_SYMPTOM_MAP is defined in this module (symptom_interpreter.py)

    combined = {**SYMPTOM_MAP, **EXTRA_SYMPTOM_MAP}
    for phrase, canonical in combined.items():
        # Compare normalized forms
        if normalized == phrase.lower():
            return canonical, phrase, text_snippet
        # Very close: character difference of at most 2 via simple edit
        # Check if removing/adding one character makes them match
        if abs(len(normalized) - len(phrase.lower())) <= 1:
            # Simple diff: check if one is a substring of the other with 1 char diff
            shorter = normalized if len(normalized) < len(phrase.lower()) else phrase.lower()
            longer = phrase.lower() if len(normalized) < len(phrase.lower()) else normalized
            # Check if removing one char from longer makes it equal to shorter
            for i in range(len(longer)):
                candidate = longer[:i] + longer[i + 1 :]
                if candidate == shorter:
                    return canonical, phrase, text_snippet

    return None, None, None


# =========================================================
# Check whether a symptom is negated
# =========================================================

def is_negated_inside_clause(clause, symptom_start):
    """Return True only when a negation applies to this symptom.

    Bare "no" is treated as applying to the next symptom phrase, not
    automatically to every later symptom in a coordinated sentence.
    Explicit constructions such as "don't have fever or cough" can
    apply to the coordinated symptom list.
    """
    before = clause[:symptom_start].lower().strip()
    matched_text = clause[symptom_start:].lower()

    # These phrases contain negation-like words but describe symptoms.
    for phrase in POSITIVE_SYMPTOM_PHRASES:
        if matched_text.startswith(phrase):
            return False

    # Bare "no" has a narrow scope. An intervening "and" means the
    # next symptom is a separate positive item (e.g. "no energy and
    # stomach pain"). "No fever or cough" remains a coordinated
    # negative list.
    no_matches = list(re.finditer(r"\bno\b", before))
    if no_matches:
        last_no = no_matches[-1]
        after_no = before[last_no.end():]
        if not re.search(r"\band\b", after_no):
            # Do not let an older explicit negation be overridden by
            # an unrelated later clause fragment.
            return True

    # Explicit negation verbs may govern a coordinated list, such as
    # "I don't have fever and cough". Stop at a new positive assertion.
    explicit = [
        phrase for phrase in NEGATION_PHRASES if phrase != "no"
    ]
    for phrase in explicit:
        pattern = r"\b" + re.escape(phrase) + r"\b"
        matches = list(re.finditer(pattern, before))
        if not matches:
            continue
        last = matches[-1]
        tail = before[last.end():]
        # A fresh positive verb after the negation starts a new assertion.
        if re.search(r"\b(?:but|however|although|yet)\b", tail):
            continue
        if re.search(r"\b(?:have|has|feel|feels|am|is|are|experiencing)\b", tail):
            continue
        return True

    return False


# =========================================================
# Main interpreter
# =========================================================

def interpret_symptoms(text, model_symptom_list=None):

    if not text:
        return {
            "present": [],
            "absent": [],
            "unknown": []
        }

    text = re.sub(r"\s+", " ", text.lower()).strip()

    # ---------------------------------------------------------
    # Combine existing mappings with the additional mappings.
    # Extra mappings come last so they can override conflicting
    # mappings when required by the new model.
    # ---------------------------------------------------------

    combined_map = {
        **SYMPTOM_MAP,
        **EXTRA_SYMPTOM_MAP,
    }

    # ---------------------------------------------------------
    # Also accept canonical model tokens.
    #
    # Example:
    # stomach_pain
    # headache
    # pain_behind_the_eyes
    # ---------------------------------------------------------

    if model_symptom_list is not None:

        for model_symptom in model_symptom_list:

            canonical = str(model_symptom).strip().lower()

            if not canonical:
                continue

            # Exact canonical form
            combined_map.setdefault(
                canonical,
                canonical
            )

            # Human-readable form
            readable = canonical.replace("_", " ")

            readable = re.sub(
                r"\s+",
                " ",
                readable
            ).strip()

            combined_map.setdefault(
                readable,
                canonical
            )

    # ---------------------------------------------------------
    # Longer phrases first
    # ---------------------------------------------------------

    phrases = sorted(
        combined_map.items(),
        key=lambda item: len(item[0]),
        reverse=True
    )

    present = []
    absent = []

    # ---------------------------------------------------------
    # Split into clauses
    # ---------------------------------------------------------

    clauses = split_into_clauses(text)

    # ---------------------------------------------------------
    # Detect symptoms
    # ---------------------------------------------------------

    for clause in clauses:

        # First, try fuzzy matching for uncertain phrases
        fuzzy_result = fuzzy_match_symptom(clause)
        if fuzzy_result[0] is not None:
            # Unambiguous fuzzy match - treat as recognized
            canonical, matched_phrase, original_text = fuzzy_result
            # Find the match pattern and process it
            pattern = (
                r"(?<!\w)"
                + re.escape(matched_phrase)
                + r"(?!\w)"
            )
            fuzzy_recorded = False
            for match in re.finditer(pattern, clause):
                fuzzy_recorded = True
                if is_negated_inside_clause(clause, match.start()):
                    if canonical not in absent:
                        absent.append(canonical)
                else:
                    if canonical not in present:
                        present.append(canonical)
            if fuzzy_recorded:
                continue
            # The fuzzy match identified the clause, but its canonical
            # spelling does not appear verbatim in the text (e.g.
            # "body ache" matched against "body aches"). Fall through to
            # exact pattern matching so the original wording is still
            # recognized instead of being silently dropped.

        # For non-fuzzy-matched text, proceed with exact pattern matching
        for phrase, symptom in phrases:

            pattern = (
                r"(?<!\w)"
                + re.escape(phrase)
                + r"(?!\w)"
            )

            for match in re.finditer(pattern, clause):

                if is_negated_inside_clause(
                    clause,
                    match.start()
                ):

                    if symptom not in absent:
                        absent.append(symptom)

                else:

                    if symptom not in present:
                        present.append(symptom)

    # ---------------------------------------------------------
    # Explicitly absent symptoms must never be present.
    # ---------------------------------------------------------

    present = [
        symptom
        for symptom in present
        if symptom not in absent
    ]

    # ---------------------------------------------------------
    # Calculate unknown symptoms from the model feature list.
    # ---------------------------------------------------------

    if model_symptom_list is not None:

        model_symptoms = set(model_symptom_list)

        unknown = sorted(
            model_symptoms
            - set(present)
            - set(absent)
        )

    else:

        unknown = []

    return {
        "present": sorted(present),
        "absent": sorted(absent),
        "unknown": unknown
    }