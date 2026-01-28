import json

from openai import OpenAI

from app.schemas import ResumeStructured
from app.settings import settings


def structure_resume_text(text: str) -> ResumeStructured:
    if not (settings.openai_api_key or "").strip():
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Add it to fastapi-backend/.env and restart the backend."
        )

    client = OpenAI(api_key=settings.openai_api_key)

    system = (
        "You are an expert resume parser. Convert raw resume text into a strict JSON object "
        "matching the provided schema. Use empty strings or empty arrays if missing. "
        "Never include keys outside the schema."
    )

    user = (
        "Return JSON with this schema:\n"
        "{\n"
        '  "name": string,\n'
        '  "email": string,\n'
        '  "phone": string,\n'
        '  "location": string,\n'
        '  "title": string,\n'
        '  "summary": string,\n'
        '  "willing_to_relocate": string,\n'
        '  "former_tcs_employee_or_contractor": string,\n'
        '  "interview_availability": string,\n'
        '  "interview_timezone": string,\n'
        '  "links": string[],\n'
        '  "skills": string[],\n'
        '  "relevant_skills": [{"skill": string, "years_required": string, "years_hands_on": string}],\n'
        '  "experience": [{"company": string, "title": string, "start": string, "end": string, "location": string, "highlights": string[]}],\n'
        '  "education": [{"school": string, "degree": string, "start": string, "end": string, "location": string}]\n'
        "}\n\n"
        "Resume text:\n"
        f"{text}"
    )

    resp = client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
    )

    content = resp.choices[0].message.content or "{}"
    data = json.loads(content)
    return ResumeStructured.model_validate(data)
