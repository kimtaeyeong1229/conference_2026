"""선정 학회 19개. 점수는 1.a 표(gist)의 '평균(정규화)' 최고값."""
FIELDS = [("ML", "머신러닝"), ("CV", "컴퓨터비전"), ("NLP", "자연어처리"), ("SP", "음성"), ("RO", "로봇")]
FIELD_EN = {"ML": "Machine learning", "CV": "Computer vision", "NLP": "NLP", "SP": "Speech", "RO": "Robotics"}
V = [  # (약칭, 분야, ccfddl 파일, 정식 명칭, 점수, 개최 주기)
    ("NeurIPS", "ML", "nips", "Conference on Neural Information Processing Systems", 1.00, "매년"),
    ("ICML", "ML", "icml", "International Conference on Machine Learning", 1.00, "매년"),
    ("AAAI", "ML", "aaai", "AAAI Conference on Artificial Intelligence", 1.00, "매년"),
    ("ICLR", "ML", "iclr", "International Conference on Learning Representations", .80, "매년"),
    ("COLT", "ML", "colt", "Annual Conference on Learning Theory", .65, "매년"),
    ("CVPR", "CV", "cvpr", "IEEE/CVF Conference on Computer Vision and Pattern Recognition", 1.00, "매년"),
    ("ICCV", "CV", "iccv", "IEEE/CVF International Conference on Computer Vision", 1.00, "홀수 해"),
    ("ECCV", "CV", "eccv", "European Conference on Computer Vision", .90, "짝수 해"),
    ("MICCAI", "CV", "miccai", "Medical Image Computing and Computer-Assisted Intervention", .65, "매년"),
    ("WACV", "CV", "wacv", "IEEE/CVF Winter Conference on Applications of Computer Vision", .20, "매년"),
    ("ACL", "NLP", "acl", "Annual Meeting of the Association for Computational Linguistics", 1.00, "매년"),
    ("EMNLP", "NLP", "emnlp", "Conference on Empirical Methods in Natural Language Processing", .95, "매년"),
    ("NAACL", "NLP", "naacl", "North American Chapter of the ACL", .70, "불규칙(22·24·25년)"),
    ("EACL", "NLP", "eacl", "European Chapter of the ACL", .30, "불규칙(23·24·26년)"),
    ("COLING", "NLP", "coling", "International Conference on Computational Linguistics", .30, "불규칙(22·24·25년)"),
    ("ICASSP", "SP", "icassp", "IEEE International Conference on Acoustics, Speech and Signal Processing", .20, "매년"),
    ("INTERSPEECH", "SP", "interspeech", "Annual Conference of the International Speech Communication Association", .20, "매년"),
    ("RSS", "RO", "rss", "Robotics: Science and Systems", .20, "매년"),
    ("IROS", "RO", "iros", "IEEE/RSJ International Conference on Intelligent Robots and Systems", .20, "매년"),
]
YEARS = range(2022, 2027)


def load_rules():
    """조사 원본(data/rules, 저장소에는 올리지 않음)에서 확인용 원문 인용을 빼고 돌려준다."""
    import json
    from pathlib import Path
    R = {}
    for f in sorted((Path(__file__).resolve().parent.parent / "data/rules").glob("*.json")):
        for v, r in json.loads(f.read_text()).items():
            r["fields"] = {k: [{q: x[q] for q in ("text", "text_en", "edition", "url") if x.get(q)} for x in a] for k, a in r["fields"].items()}
            R[v] = r
    return R
