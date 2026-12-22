from pathlib import Path
import pandas as pd

# CONFIGURATION
MIN_SYMPTOMS = 3
MIN_MATCH_SCORE = 0.65

# Diagnostic only; not used as a rejection threshold.
RUNNER_UP_MARGIN = 0.05

# CANONICAL SYMPTOM NAMES
CANONICAL_MAP = {
    "high_fever": "fever",
    "mild_fever": "fever",
    "dischromic _patches": "dischromic_patches",
    "foul_smell_of urine": "foul_smell_of_urine",
    "spotting_ urination": "spotting_urination",
    "swollen_extremeties": "swollen_extremities",
}


def clean_symptom(value):
    value = str(value).strip().lower()
    return CANONICAL_MAP.get(value, value)


# LOAD DATASET PROFILES
DATASET_PATH = (
    Path(__file__).resolve().parent.parent / "dataset.csv"
)


def load_profiles():

    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATASET_PATH}"
        )

    df = pd.read_csv(DATASET_PATH)
    symptom_columns = df.columns[1:]

    profile_to_disease = {}

    for _, row in df[symptom_columns].iterrows():

        profile = tuple(sorted(set(
            clean_symptom(value)
            for value in row
            if pd.notna(value) and str(value).strip()
        )))

        if not profile:
            continue

        disease = str(df.loc[row.name, "Disease"]).strip()

        if profile in profile_to_disease:
            previous = profile_to_disease[profile]

            if previous != disease:
                raise ValueError(
                    f"Conflicting profile: {profile} -> "
                    f"{previous} / {disease}"
                )
        else:
            profile_to_disease[profile] = disease

    return [
        {
            "disease": disease,
            "profile": set(profile),
        }
        for profile, disease in profile_to_disease.items()
    ]


PROFILES = load_profiles()


# SIMILARITY FUNCTIONS
def jaccard_similarity(user_symptoms, profile):

    user = set(user_symptoms)
    candidate = set(profile)
    union = user | candidate

    if not union:
        return 0.0

    return len(user & candidate) / len(union)


def containment_score(user_symptoms, profile):

    user = set(user_symptoms)
    candidate = set(profile)

    if not user:
        return 0.0

    return len(user & candidate) / len(user)


def combined_score(user_symptoms, profile):

    jaccard = jaccard_similarity(user_symptoms, profile)
    containment = containment_score(user_symptoms, profile)

    return 0.25 * jaccard + 0.75 * containment


# =========================================================
# FOLLOW-UP QUESTION GENERATION
# =========================================================

def generate_follow_up_questions(user_symptoms, user_set, best_candidate=None, candidates=None):
    """
    Generate neutral, relevant follow-up questions based on user symptoms
    and available disease profiles.
    Does not assume the user has any additional symptoms.
    """
    questions = []

    # Get all symptoms from dataset profiles that are relevant
    relevant_symptoms = set()

    if best_candidate and candidates:
        # Find the best candidate's profile symptoms
        for c in candidates:
            if c.get("disease") == best_candidate:
                relevant_symptoms.update(c.get("profile", set()))

    # If no specific candidate, use all profile symptoms
    if not relevant_symptoms:
        for item in PROFILES:
            relevant_symptoms.update(item.get("profile", set()))

    # Find symptoms from profiles that the user hasn't reported
    user_set_lower = {s.lower() for s in user_symptoms}
    missing_symptoms = [s for s in relevant_symptoms if s.lower() not in user_set_lower]

    # Neutral question templates - don't assume the user has the symptom
    question_templates = {
        "fever": "Have you experienced any fever or chills?",
        "high_fever": "Have you had a high fever?",
        "mild_fever": "Have you had a mild fever?",
        "chills": "Have you experienced chills or shivering?",
        "sweating": "Have you noticed excessive sweating?",
        "headache": "Do you have any headaches?",
        "dizziness": "Have you felt dizzy or lightheaded?",
        "fatigue": "Have you been feeling unusually tired or fatigued?",
        "lethargy": "Have you been feeling lethargic?",
        "weakness": "Have you felt weak?",
        "cough": "Are you experiencing any cough?",
        "breathlessness": "Have you felt short of breath or had difficulty breathing?",
        "chest_pain": "Do you have any chest pain or discomfort?",
        "palpitations": "Have you noticed your heart racing or palpitations?",
        "sore_throat": "Do you have a sore throat?",
        "runny_nose": "Do you have a runny nose?",
        "congestion": "Do you have nasal congestion?",
        "sneezing": "Have you been sneezing frequently?",
        "nausea": "Have you felt nauseous or sick to your stomach?",
        "vomiting": "Have you been vomiting?",
        "stomach_pain": "Do you have any stomach or abdominal pain?",
        "abdominal_pain": "Do you have any abdominal pain?",
        "diarrhoea": "Have you had diarrhea or loose stools?",
        "constipation": "Have you been constipated?",
        "indigestion": "Have you had indigestion?",
        "acidity": "Have you experienced acidity or heartburn?",
        "loss_of_appetite": "Have you lost your appetite?",
        "skin_rash": "Have you noticed any skin rash or changes?",
        "itching": "Do you have any itching?",
        "joint_pain": "Do you have any joint pain?",
        "muscle_pain": "Do you have any muscle aches or pains?",
        "back_pain": "Do you have any back pain?",
        "joint_pain": "Do you have any joint pain?",
        "swelling_joints": "Have you noticed any joint swelling?",
        "stiff_neck": "Do you have a stiff neck?",
        "stomach_pain": "Do you have any stomach pain?",
        "nausea": "Have you felt nauseous?",
        "vomiting": "Have you been vomiting?",
        "diarrhoea": "Have you had diarrhea?",
        "constipation": "Have you been constipated?",
    }

    # Generate questions for missing symptoms
    for symptom in missing_symptoms:
        question = question_templates.get(symptom)
        if question:
            questions.append(question)
        if len(questions) >= 6:
            break

    # If we don't have enough specific questions, add general ones
    if len(questions) < 3:
        general_questions = [
            "How long have you been experiencing these symptoms?",
            "Are the symptoms getting worse, better, or staying the same?",
            "Have you taken any medication for these symptoms?",
            "Do you have any known allergies?",
            "Have you been in contact with anyone who is sick?",
        ]
        for q in general_questions:
            if len(questions) >= 6:
                break
            questions.append(q)

    return questions[:6]


def generate_symptom_explanation(match, user_symptoms):
    """
    Generate an explanation of which entered symptoms support the possible condition.
    Only uses symptom overlap from the dataset - no invented medical associations.
    """
    if not match or match.get("status") != "match":
        return ""

    matched_symptoms = match.get("matched_symptoms", [])
    if not matched_symptoms:
        return ""

    # Format symptoms for display
    formatted = [s.replace("_", " ") for s in matched_symptoms]

    if len(formatted) == 1:
        return f"Your symptom of {formatted[0]} is associated with this condition in our dataset."
    elif len(formatted) == 2:
        return f"Your symptoms of {formatted[0]} and {formatted[1]} are associated with this condition in our dataset."
    else:
        last = formatted[-1]
        rest = ", ".join(formatted[:-1])
        return f"Your symptoms of {rest}, and {last} are associated with this condition in our dataset."


# MAIN MATCHING FUNCTION
def find_best_profile_match(present_symptoms):

    cleaned = sorted(set(
        clean_symptom(symptom)
        for symptom in present_symptoms
        if str(symptom).strip()
    ))

    if len(cleaned) < MIN_SYMPTOMS:
        return {
            "status": "insufficient_evidence",
            "reason": (
                f"At least {MIN_SYMPTOMS} recognized "
                "symptoms are required."
            ),
            "symptoms": cleaned,
            "disease": None,
            "match_score": 0.0,
            "jaccard_score": 0.0,
            "containment_score": 0.0,
            "why_insufficient": (
                f"At least {MIN_SYMPTOMS} recognized symptoms are required "
                "for a supported profile match. "
                "Please provide at least 3 symptoms for an assessment."
            ),
            "follow_up_questions": [
                "How long have you been experiencing these symptoms?",
                "Do you have any other symptoms you haven't mentioned?",
                "Do you have any known allergies or allergies to medications?",
                "Do you have any other health conditions we should know about?"
            ],
        }

    user_set = set(cleaned)

    # Keep the best profile for each disease.
    disease_candidates = {}

    for item in PROFILES:

        profile = item["profile"]
        disease = item["disease"]

        score = combined_score(user_set, profile)
        jaccard = jaccard_similarity(user_set, profile)
        containment = containment_score(user_set, profile)

        candidate = {
            "disease": disease,
            "profile": sorted(profile),
            "score": score,
            "jaccard": jaccard,
            "containment": containment,
            "matched_symptoms": sorted(user_set & profile),
            "matched_count": len(user_set & profile),
        }

        previous = disease_candidates.get(disease)

        if previous is None or (
            candidate["score"],
            candidate["containment"],
            candidate["jaccard"],
            candidate["matched_count"],
        ) > (
            previous["score"],
            previous["containment"],
            previous["jaccard"],
            previous["matched_count"],
        ):
            disease_candidates[disease] = candidate

    # Rank diseases rather than individual profiles.
    candidates = sorted(
        disease_candidates.values(),
        key=lambda item: (
            item["score"],
            item["containment"],
            item["jaccard"],
            item["matched_count"],
        ),
        reverse=True,
    )

    best = candidates[0]
    runner_up = candidates[1] if len(candidates) > 1 else None

    best_score = best["score"]

    runner_up_score = (
        runner_up["score"] if runner_up else 0.0
    )

    score_margin = best_score - runner_up_score

    # Detect exact ties between diseases.
    tied_diseases = sorted(
        item["disease"]
        for item in candidates
        if abs(item["score"] - best_score) < 1e-12
    )

    if len(tied_diseases) > 1:
        follow_up_questions = generate_follow_up_questions(
            cleaned, user_set, best["disease"], candidates
        )
        return {
            "status": "insufficient_evidence",
            "reason": (
                "Multiple diseases have equally strong "
                "symptom-profile matches."
            ),
            "symptoms": cleaned,
            "disease": None,
            "match_score": round(best_score, 4),
            "jaccard_score": round(best["jaccard"], 4),
            "containment_score": round(best["containment"], 4),
            "ambiguous_conditions": tied_diseases,
            "runner_up_score": round(runner_up_score, 4),
            "score_margin": round(score_margin, 4),
            "threshold_met": best_score >= MIN_MATCH_SCORE,
            "why_insufficient": (
                "Multiple diseases have equally strong "
                "symptom-profile matches."
            ),
            "follow_up_questions": follow_up_questions,
        }

    # Reject close competing disease-profile matches.
    if score_margin < RUNNER_UP_MARGIN:
        follow_up_questions = generate_follow_up_questions(
            cleaned, user_set, best["disease"], candidates
        )
        return {
            "status": "insufficient_evidence",
            "reason": (
                "The two strongest disease profiles are too close. "
                "Further clinical evaluation is needed."
            ),
            "symptoms": cleaned,
            "disease": None,
            "match_score": round(best_score, 4),
            "jaccard_score": round(best["jaccard"], 4),
            "containment_score": round(best["containment"], 4),
            "ambiguous_conditions": [
                best["disease"],
                runner_up["disease"] if runner_up else None,
            ],
            "runner_up_score": round(runner_up_score, 4),
            "score_margin": round(score_margin, 4),
            "threshold_met": best_score >= MIN_MATCH_SCORE,
            "why_insufficient": (
                "The two strongest disease profiles are too close. "
                "Further clinical evaluation is needed to distinguish between them."
            ),
            "follow_up_questions": follow_up_questions,
        }

    if best_score < MIN_MATCH_SCORE:
        follow_up_questions = generate_follow_up_questions(
            cleaned, user_set, best["disease"], candidates
        )
        return {
            "status": "insufficient_evidence",
            "reason": (
                "The reported symptoms do not provide "
                "enough evidence for a supported "
                "symptom-profile match."
            ),
            "symptoms": cleaned,
            "disease": None,
            "match_score": round(best_score, 4),
            "jaccard_score": round(best["jaccard"], 4),
            "containment_score": round(best["containment"], 4),
            "best_candidate": best["disease"],
            "matched_symptoms": best["matched_symptoms"],
            "runner_up_score": round(runner_up_score, 4),
            "score_margin": round(score_margin, 4),
            "threshold_met": False,
            "why_insufficient": (
                "The reported symptoms do not provide enough evidence "
                "for a supported symptom-profile match. At least 3 recognized "
                "symptoms are required, and the best match score {best_score:.4f} "
                "is below the minimum threshold of {MIN_MATCH_SCORE}. "
                "Further symptom information is needed for a reliable assessment."
            ).format(best_score=best_score, MIN_MATCH_SCORE=MIN_MATCH_SCORE),
            "follow_up_questions": follow_up_questions,
        }

    follow_up_questions = generate_follow_up_questions(
        cleaned, user_set, best["disease"], candidates
    )
    symptom_explanation = generate_symptom_explanation(
        {"status": "match", "matched_symptoms": best["matched_symptoms"]}, cleaned
    )
    return {
        "status": "match",
        "reason": "Strong symptom-profile match.",
        "symptoms": cleaned,
        "disease": best["disease"],
        "match_score": round(best_score, 4),
        "jaccard_score": round(best["jaccard"], 4),
        "containment_score": round(best["containment"], 4),
        "matched_profile": best["profile"],
        "matched_symptoms": best["matched_symptoms"],
        "runner_up_disease": (
            runner_up["disease"] if runner_up else None
        ),
        "runner_up_score": round(runner_up_score, 4),
        "score_margin": round(score_margin, 4),
        "threshold_met": True,
        "best_candidate": best["disease"],
        "symptom_explanation": symptom_explanation,
        "follow_up_questions": follow_up_questions,
    }


