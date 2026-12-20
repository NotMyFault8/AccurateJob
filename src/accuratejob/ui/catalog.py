"""Question catalogue for the answer bank page: common open questions + writing tips.

Each type needs at least one answer you wrote for the pipeline to edit minimally; types without one are left for you to write.
"""

from __future__ import annotations

QUESTION_TYPES: dict[str, dict] = {
    "why_role": {
        "label": "Why this role", "words": [120, 220],
        "tips": ["Say which part of this kind of work you enjoy, ideally from a real experience", "Leave one sentence that can take a company detail; the system adds something specific from the JD there",
                 "Don't name a company; the system adapts it for each one"],
    },
    "why_company": {
        "label": "Why this company", "words": [100, 200],
        "tips": ["Write how you choose companies (product, data, ways of working) rather than praising the company", "The system picks a non-repeated detail from the JD to follow your criteria"],
    },
    "project": {
        "label": "Proudest project", "words": [130, 250],
        "tips": ["One project in depth: problem → your decisions → result (with numbers)", "Numbers must also be in the story bank facts, or the fact check blocks them"],
    },
    "challenge": {
        "label": "A hard problem you solved", "words": [120, 230],
        "tips": ["Focus on how you found the problem and what you ruled out", "End with the habit you took from it"],
    },
    "teamwork": {
        "label": "Teamwork / communication", "words": [110, 200],
        "tips": ["Describe a specific time you worked with non-technical colleagues", "Say what you adjusted so they could use your results more easily"],
    },
    "learning": {
        "label": "Learning something fast", "words": [100, 200],
        "tips": ["What you learned, how long it took, and how you checked you really learned it"],
    },
    "failure": {
        "label": "Failure / a mistake", "words": [100, 200],
        "tips": ["A real small mistake is more credible than an invented big failure", "Focus on what you did differently afterwards"],
    },
    "strength": {
        "label": "Strengths / about you", "words": [80, 180],
        "tips": ["One strength + one example that proves it"],
    },
    "letter_opening": {
        "label": "Letter opening", "words": [10, 60],
        "tips": ["One or two sentences in your own words on why you work in data. Letters keep them as written."],
    },
    "cover_letter": {
        "label": "General cover letter", "words": [180, 320],
        "tips": ["Write [company] and [role] where the names belong; they are filled in for each job, even without a model",
                 "Keep your usual greeting and sign-off; [name] is replaced with your name"],
    },
    "other": {"label": "Other", "words": [60, 250], "tips": ["Other open questions on the form"]},
}

COMMON_QUESTIONS: list[dict[str, str]] = [
    {"q": "Why are you interested in this role?", "t": "why_role"},
    {"q": "What excites you about working with data at a company like ours?", "t": "why_role"},
    {"q": "Why do you want to work at our company?", "t": "why_company"},
    {"q": "What do you look for in a team or employer?", "t": "why_company"},
    {"q": "Tell us about a project you are proud of.", "t": "project"},
    {"q": "Describe an end-to-end data project you built.", "t": "project"},
    {"q": "Describe a time you solved a difficult technical problem.", "t": "challenge"},
    {"q": "Tell us about a time your analysis or model was wrong. How did you find out?", "t": "challenge"},
    {"q": "Describe a time you explained a technical result to a non-technical audience.", "t": "teamwork"},
    {"q": "Tell us about a time you disagreed with a teammate.", "t": "teamwork"},
    {"q": "Describe how you learned a new tool or technology quickly.", "t": "learning"},
    {"q": "Tell us about a mistake you made and what you changed afterwards.", "t": "failure"},
    {"q": "What is your greatest strength?", "t": "strength"},
    {"q": "Tell us about yourself.", "t": "strength"},
    {"q": "Why do you work with data?", "t": "letter_opening"},
    {"q": "Cover letter", "t": "cover_letter"},
    {"q": "Is there anything else you would like us to know?", "t": "other"},
]

STORY_TAGS = ["technical_challenge", "data_quality", "modeling", "debugging", "communication", "teamwork",
              "ownership", "learning", "failure", "leadership", "internship", "proud_project"]
