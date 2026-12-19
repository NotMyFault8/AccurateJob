"""答案库页面用的题目目录：常见开放题 + 写作提示。

每个题型至少写一条亲笔回答，流水线才能在原话上做最小改写；没有同类原话的题会留给你手写。
"""

from __future__ import annotations

QUESTION_TYPES: dict[str, dict] = {
    "why_role": {
        "label": "为什么想做这个岗位", "words": [120, 220],
        "tips": ["写你喜欢这类工作的哪一部分，最好来自一次真实经历", "留一句可以替换成公司细节的话，系统会在这里加入 JD 里的具体内容",
                 "不要写公司名，系统会针对每家公司改写"],
    },
    "why_company": {
        "label": "为什么想来这家公司", "words": [100, 200],
        "tips": ["写你挑公司的标准（产品、数据、团队方式），而不是夸公司", "系统会从 JD 里挑一句不重复的细节接到你的标准后面"],
    },
    "project": {
        "label": "最自豪的项目", "words": [130, 250],
        "tips": ["一个项目讲透：问题 → 你做的决定 → 结果（带数字）", "数字必须也写进故事库的 facts，否则事实核查会拦截"],
    },
    "challenge": {
        "label": "解决过的难题", "words": [120, 230],
        "tips": ["重点写你怎么发现问题、排除了什么", "结尾写你从中养成的习惯"],
    },
    "teamwork": {
        "label": "团队合作 / 沟通", "words": [110, 200],
        "tips": ["写一个和非技术同事合作的具体场景", "说清楚你调整了什么，让对方更容易用你的结果"],
    },
    "learning": {
        "label": "快速学习新东西", "words": [100, 200],
        "tips": ["写学了什么、用多久、怎么验证自己真的学会了"],
    },
    "failure": {
        "label": "失败 / 犯过的错", "words": [100, 200],
        "tips": ["真实的小错误比编出来的大失败更可信", "重点是之后你改变了什么做法"],
    },
    "strength": {
        "label": "优势 / 自我介绍", "words": [80, 180],
        "tips": ["一个优势 + 一个能证明它的例子"],
    },
    "letter_opening": {
        "label": "信件开头", "words": [10, 60],
        "tips": ["用一两句自己的话讲为什么做数据这一行。生成信件时会原样保留。"],
    },
    "cover_letter": {
        "label": "通用求职信", "words": [180, 320],
        "tips": ["写一封不带公司名、不带职位名的通用信，系统会补上公司、职位和一个 JD 细节",
                 "保留你的称呼和落款习惯，用 {name} 之类的占位符会被替换"],
    },
    "other": {"label": "其他", "words": [60, 250], "tips": ["表单里出现的其他开放题"]},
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
