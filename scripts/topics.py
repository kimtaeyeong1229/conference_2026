"""제목(가중치 3)과 초록(가중치 1)의 핵심어로 논문을 세부 주제 하나에 배정한다. 모든 학회·연도에 같은 규칙을 쓴다."""
import re

T = [  # (코드, 한국어, 영어, 색, 패턴)
    ("asr", "음성 인식", "Speech recognition", "#e4572e", r"speech recognition|\basr\b|speech-to-text|transcription|keyword spotting|wake word|transducer|\bctc\b|whisper|speech translation|spoken language understanding|code-switch\w* speech|dysarthri"),
    ("tts", "음성 합성·변환", "Speech synthesis", "#f08a4b", r"text-to-speech|\btts\b|speech synthesis|voice conversion|vocoder|voice cloning|speech generation|neural codec|speech codec|singing voice|prosody|expressive speech|talking head"),
    ("spk", "화자·감정·음성 특성", "Speaker, emotion & paralinguistics", "#c44536", r"speaker (?:verif|recog|diari|embed|ident|extract)\w*|diarization|speech emotion|emotion recognition|anti-spoof\w*|spoofing|deepfake audio|audio deepfake|paralinguist|phonetic|phoneme|vowel|pronunciation|articulat\w+|pathological speech|speech perception|\bl2 (?:speech|speakers)|speech"),
    ("aud", "오디오·음악·음질 향상", "Audio, music & enhancement", "#b5179e", r"speech enhancement|source separation|speech separation|noise suppression|dereverb\w*|echo cancell\w*|beamform\w*|microphone|sound event|acoustic scene|audio (?:captioning|tagging|classification|generation|language|understanding)|music\w*|audio|acoustic|spatial audio|hearing|sound"),
    ("med", "의료·바이오", "Medical & bio", "#2a9d8f", r"medical|clinical|patient|\bmri\b|\bct\b|x-ray|radiolog\w*|patholog\w*|histolog\w*|tumou?r|cancer|lesion|surgical|surgery|ultrasound|organ|cardiac|brain|\beeg\b|\bfmri\b|health\w*|disease|diagnos\w*|retinal|endoscop\w*|cell"),
    ("sci", "과학·분자·물리", "AI for science", "#40916c", r"protein|molecul\w*|drug|chemi\w+|material discovery|crystal|\bpdes?\b|partial differential|physics-informed|neural operator|weather|climate|genom\w*|\bdna\b|\brna\b|quantum|scientific discovery|remote sensing|satellite|earth observation"),
    ("3d", "3D·기하·렌더링", "3D & rendering", "#3a86ff", r"\b3d\b|gaussian splatting|\bnerf\b|radiance field|point clouds?|depth estimation|stereo|multi-view|\bslam\b|pose estimation|camera pose|mesh|scene reconstruction|novel view|visual localization|structure-from-motion|geometry|occupancy"),
    ("vid", "비디오·동작", "Video & motion", "#4361ee", r"video|optical flow|action recognition|temporal action|human motion|motion generation|tracking|gesture|gait|talking face|moment retrieval"),
    ("low", "영상 복원·저수준 비전", "Image restoration", "#4cc9f0", r"super-resolution|denois\w+ (?:image|network)|image denoising|deblur\w*|dehaz\w*|derain\w*|low-light|image restoration|image enhancement|image quality|inpainting|compression artifacts|image compression|hyperspectral|computational imaging|\bhdr\b|demosaic\w*"),
    ("rec", "인식·검출·분할", "Recognition & detection", "#4895ef", r"object detection|segment\w*|image classification|re-identification|face recognition|facial|open-vocabulary|anomaly detection|few-shot (?:classification|object|image)|visual recognition|detector|salien\w*|\bvit\b|vision transformer|\bocr\b|scene text|counting|instance|image"),
    ("rob", "로봇·자율주행", "Robotics & driving", "#6d597a", r"robot\w*|manipulation|autonomous driving|vision-language-action|\bvla\b|navigation|trajectory prediction|embodied|driving|world models?|grasp\w*|locomotion|sim-to-real"),
    ("mm", "멀티모달·비전언어", "Multimodal", "#7209b7", r"multimodal|multi-modal|vision-language|\bmllms?\b|\bvlms?\b|\blvlms?\b|visual question answering|\bvqa\b|image-text|image captioning|\bclip\b|cross-modal|visual grounding|text-to-image retrieval|audio-visual|visual reasoning"),
    ("gen", "생성 모델(확산·플로)", "Generative models", "#9d4edd", r"diffusion|flow matching|generative model\w*|text-to-image|image generation|image editing|\bgans?\b|adversarial network|score-based|rectified flow|variational autoencoder|\bvaes?\b|normalizing flow|personaliz\w+ generation|style transfer|video generation"),
    ("rl", "강화학습·의사결정", "Reinforcement learning", "#ff7b00", r"reinforcement learning|\brl\b|\bmdps?\b|markov decision|bandits?|offline rl|policy (?:gradient|optimization|learning)|q-learning|actor-critic|imitation learning|multi-agent (?:rl|reinforcement|system)|reward function|exploration|planning|game"),
    ("agent", "LLM 추론·에이전트", "LLM reasoning & agents", "#ff9e00", r"agents?\b|agentic|reasoning|chain-of-thought|\bcot\b|tool (?:use|calling|learning)|code generation|\bcode\b|mathematical|math|theorem prov\w*|test-time (?:scaling|compute)|self-refine\w*|in-context learning|prompt\w*|planning with"),
    ("llm", "LLM 학습·정렬·효율", "LLM training & efficiency", "#ffb703", r"large language models?|\bllms?\b|language models?|preference optimization|\bdpo\b|\brlhf\b|alignment|instruction tuning|fine-tuning|\blora\b|quantiz\w*|prun\w*|kv cache|speculative decoding|mixture-of-experts|\bmoe\b|pre-?training|long[- ]context|attention|token\w*|scaling law|knowledge distillation|inference"),
    ("safe", "안전·공정·해석", "Safety, fairness & interpretability", "#d00000", r"safety|jailbreak\w*|red-?teaming|adversarial (?:attack|example|robust|training)\w*|backdoor|poisoning|privacy|private|federated|unlearning|fair\w*|bias(?:es)?\b|toxic\w*|hate speech|watermark\w*|interpretab\w*|explainab\w*|explanation|sparse autoencoder|hallucinat\w*|trustworth\w*|membership inference|copyright|misinformation|fake news|deepfake"),
    ("the", "이론·최적화", "Theory & optimization", "#6c757d", r"convergence|regret|sample complexity|generalization bound|minimax|convex|stochastic gradient|\bsgd\b|lower bound|upper bound|optimal transport|complexity|provabl\w*|theoretical|theory|statistical|estimat(?:or|ion of)|kernel|gaussian process\w*|bayesian|causal\w*|matrix|optimization|approximation|sampling|langevin|variational inference|online learning|learnability|\bpac\b|polynomial|algorithm\w*"),
    ("gts", "그래프·시계열·정형", "Graphs, time series & tabular", "#588157", r"graph\w*|\bgnns?\b|time[- ]series|forecasting|tabular|spatio-?temporal|knowledge graph|link prediction|recommend\w*|collaborative filtering|clustering|traffic|hypergraph|combinatorial|anomaly"),
    ("rep", "표현·전이·지속 학습", "Representation & transfer", "#8d99ae", r"self-supervised|contrastive learning|representation learning|domain adaptation|domain generalization|out-of-distribution|continual learning|incremental|transfer learning|meta-learning|few-shot|semi-supervised|long-tail\w*|noisy label\w*|active learning|distribution shift|test-time adaptation|multi-task|neural network\w*|spiking|dataset distillation|calibration|uncertainty"),
    ("mt", "번역·다국어", "Translation & multilingual", "#bc6c25", r"machine translation|translat\w+|multilingual\w*|cross-lingual|low-resource|bilingual|african|arabic|chinese|indic|languages\b|dialect\w*|transliteration"),
    ("ie", "질의응답·검색·정보추출", "QA, retrieval & extraction", "#dda15e", r"question answering|\bqa\b|retriev\w*|\brag\b|information extraction|named entity|\bner\b|relation extraction|event extraction|entity|document\w*|reading comprehension|fact[- ]check\w*|knowledge edit\w*|knowledge base|text-to-sql|reranking|passage"),
    ("dlg", "대화·요약·텍스트 생성", "Dialogue & generation", "#e9c46a", r"dialogue?\w*|conversation\w*|summari[sz]\w*|text generation|story|persona\w*|role-play\w*|chatbot|paraphras\w*|simplification|creative|writing|response generation|emotional support"),
    ("lin", "언어 분석·평가·자원", "Linguistics, evaluation & resources", "#a98467", r"syntax|syntactic|semantic (?:parsing|role|change)|morpholog\w*|linguistic\w*|pars(?:ing|er)|corpus|corpora|annotat\w*|benchmark\w*|sentiment|stance|argument\w*|discourse|coreference|metaphor|lexic\w*|word (?:sense|embedding)\w*|text classification|social media|psycholinguist\w*|cultural|evaluat\w+ (?:of|metrics?)|treebank|humor"),
]
OTHER = ("etc", "기타", "Other", "#adb5bd")
RX = [(c, re.compile(p, re.I)) for c, _, _, _, p in T]
# 넓은 말(speech, image, algorithm …)만 걸린 주제가 구체적인 주제를 이기지 못하도록 낮춘다
GEN = re.compile(r"^(speech|image|audio|sound|instance|algorithms?|organ|cell|agents?|code|token\w*|attention|inference|benchmark\w*|languages|game|theory|theoretical|optimization|language models?|large language models?|llms?|math|estimation of|clustering|neural networks?|document\w*|statistical|sampling|approximation|matrix|complexity|geometry|instances|segments?|prompts?|graphs?|personas?|bias|fair|private|explanations?|translat\w+|annotat\w*|knowledge distillation|fine-tuning|pre-?training|alignment|exploration|planning|convergence|reasoning|evaluat\w+ .*)$", re.I)


def score(text):
    out = {}
    for c, rx in RX:
        hits = [m.group(0).lower() for m in rx.finditer(text)]
        if hits:
            out[c] = sum((.35 if GEN.match(h) else 1) * (1 / (1 + .5 * hits[:i].count(h))) for i, h in enumerate(hits))
    return out


def classify(title, abstract=""):
    a, b = score(title), score((abstract or "")[:1800])
    t = {c: 3 * a.get(c, 0) + b.get(c, 0) for c in {*a, *b}}
    return max(t, key=lambda c: (t[c], -[x[0] for x in RX].index(c))) if t else "etc"
