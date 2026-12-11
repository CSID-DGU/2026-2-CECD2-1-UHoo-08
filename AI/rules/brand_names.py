"""질의에서 브랜드를 찾고, 상품의 브랜드와 견준다.

상품 마스터의 브랜드 칸은 영문이다("DR.G"). 사용자는 "닥터지" 라고 쓴다. 둘을 같은
브랜드로 보려면 한글 이름이 있어야 해서 표로 둔다.

    BRANDS      브랜드 칸의 값 → 한글 이름들. 앞의 것이 화면에 보일 이름이다
    find        질의에서 브랜드를 찾아 브랜드 칸의 값으로 돌려준다. 없으면 None
    same        상품의 브랜드가 그 브랜드인지
    label       화면에 보일 이름

표에 없는 브랜드는 찾지 못한다. 그런 질의는 브랜드 없이 찾던 대로 돈다. 상품 마스터에
브랜드가 새로 들어오면 여기에 한글 이름을 더한다.

질의에서는 낱말의 앞에서만 찾는다. "닥터지에서 나온" 은 찾고, 낱말 가운데에 우연히 든
글자는 찾지 않는다. 이름 뒤에는 조사("에서"), 제품을 가리키는 말("꺼"), 제품 종류("크림")만
붙을 수 있다. "머지않아" 를 머지로 읽지 않게 하려는 것이다. 영문 이름은 낱말 전체가 같아야 한다.

DB 없이 받은 값만으로 돈다.
"""
from __future__ import annotations

import re

from rules.product_types import CATEGORY_TYPES, GROUPS, SYNONYMS

BRANDS: dict[str, tuple[str, ...]] = {
    "ESPOIR": ("에스쁘아",),
    "DR.G": ("닥터지",),
    "HERA": ("헤라",),
    "ROUND LAB": ("라운드랩",),
    "ROM&ND": ("롬앤",),
    "THE SAEM": ("더샘",),
    "LANEIGE": ("라네즈",),
    "LUNA": ("루나",),
    "MA:NYO": ("마녀공장",),
    "AESTURA": ("에스트라",),
    "WAKEMAKE": ("웨이크메이크",),
    "TORRIDEN": ("토리든",),
    "TOCOBO": ("토코보",),
    "CELL FUSION C": ("셀퓨전씨",),
    "BANILA CO": ("바닐라코",),
    "WELLAGE": ("웰라쥬",),
    "MAC": ("맥",),
    "PERIPERA": ("페리페라",),
    "CLIO": ("클리오",),
    "PLANTNARA": ("식물나라",),
    "GOODAL": ("구달",),
    "ES NATURE": ("에스네이처",),
    "HINCE": ("힌스",),
    "AGE20S": ("에이지투웨니스",),
    "ABOUT TONE": ("어바웃톤",),
    "CNP": ("씨앤피", "차앤박"),
    "ILLIYOON": ("일리윤",),
    "LA ROCHE-POSAY": ("라로슈포제",),
    "BIODERMA": ("바이오더마",),
    "FWEE": ("퓌",),
    "EDITB": ("에딧비",),
    "ABIB": ("아비브",),
    "LOVEFLEUR": ("러브플레르",),
    "ISNTREE": ("이즈앤트리",),
    "SKIN1004": ("스킨천사",),
    "BRING GREEN": ("브링그린",),
    "VT COSMETICS": ("브이티",),
    "TIRTIR": ("티르티르",),
    "BBIA": ("삐아",),
    "COLORGRAM": ("컬러그램",),
    "BIORE": ("비오레",),
    "CODE GLOKOLOR": ("코드글로컬러",),
    "AMUSE": ("어뮤즈",),
    "SCINIC": ("싸이닉",),
    "ESTEE LAUDER": ("에스티로더",),
    "INNISFREE": ("이니스프리",),
    "DIOR": ("디올",),
    "REDENCE": ("리덴스",),
    "EXCERAPY": ("엑쎄라피",),
    "ANUA": ("아누아",),
    "TONYMOLY": ("토니모리",),
    "SKINCEUTICALS": ("스킨수티컬즈",),
    "PHYSIOGEL": ("피지오겔",),
    "VERAMORE": ("베라모어",),
    "DR.ELSIA": ("닥터엘시아",),
    "BENEFIT": ("베네피트",),
    "DEAR.A": ("디어에이",),
    "BEYOND": ("비욘드",),
    "EGLIPS": ("이글립스",),
    "NAMING": ("네이밍",),
    "TFIT": ("티핏",),
    "RISKY BEAUTY": ("리스키뷰티", "리스키"),
    "ALTERNATIVE STEREO": ("얼터너티브스테레오",),
    "JUNGSAEMMOOL": ("정샘물",),
    "VDL": ("브이디엘",),
    "COSRX": ("코스알엑스",),
    "AHC": ("에이에이치씨",),
    "DEWYTREE": ("듀이트리",),
    "BIO-OIL": ("바이오오일",),
    "URIAGE": ("유리아쥬",),
    "BEAUTY OF JOSEON": ("조선미녀",),
    "VASELINE": ("바세린",),
    "DINTO": ("딘토",),
    "YSL": ("입생로랑",),
    "SENSEL": ("센슬",),
    "AEQUWA": ("에쿠와",),
    "HARUHARU WONDER": ("하루하루원더",),
    "SO NATURAL": ("소내추럴",),
    "AMPLE:N": ("앰플엔",),
    "REJUVENIL": ("리쥬베닐",),
    "CETAPHIL": ("세타필",),
    "MINIER": ("미니어",),
    "WONJUNGYO": ("원정요",),
    "SIABARRIER": ("시아베리어",),
    "MEDICUBE": ("메디큐브",),
    "CURECODE": ("큐어코드",),
    "LABCLE": ("랩클",),
    "ATHE": ("아떼",),
    "ERBORIAN": ("에르보리앙",),
    "GPDERM": ("지피덤",),
    "TOUCH IN SOL": ("터치인솔",),
    "2AN": ("투에이엔",),
    "LABOREVE": ("라보레브",),
    "BOM": ("비오엠",),
    "OPERA": ("오페라",),
    "NUGRAY": ("누그레이",),
    "MAMONDE": ("마몽드",),
    "DR.JART+": ("닥터자르트",),
    "KIMJEONGMOON ALOE": ("김정문알로에",),
    "DROP BE COLORS": ("드롭비컬러즈", "드롭비"),
    "NARS": ("나스",),
    "YOUNJAK": ("연작",),
    "LILYBYRED": ("릴리바이레드",),
    "NUXE": ("눅스",),
    "LILYEVE": ("릴리이브",),
    "ETUDE": ("에뛰드",),
    "BIOHEAL BOH": ("바이오힐보", "바이오힐"),
    "CAREZONE": ("케어존",),
    "DOMINAS": ("도미나스",),
    "3CE": ("쓰리씨이",),
    "LAKA": ("라카",),
    "BLISTEX": ("블리스텍스",),
    "DECORTE": ("데코르테", "코스메데코르테"),
    "OIAD": ("오아드",),
    "UGLY LOVELY": ("어글리러블리",),
    "GREEN FINGER": ("그린핑거",),
    "AOU": ("에이오유",),
    "CANMAKE": ("캔메이크",),
    "NUSE": ("누즈",),
    "NUMBUZIN": ("넘버즈인",),
    "ZEROID": ("제로이드",),
    "ISOI": ("아이소이",),
    "KATE": ("케이트",),
    "THEMEDIDR": ("더메디닥터",),
    "KAHI": ("가히",),
    "SHISEIDO": ("시세이도",),
    "CELIMAX": ("셀리맥스",),
    "SKINFOOD": ("스킨푸드",),
    "PERCELL": ("퍼셀",),
    "MEDIHEAL": ("메디힐",),
    "BURT'S BEES": ("버츠비",),
    "MERZY": ("머지",),
    "ODDTYPE": ("오드타입",),
    "TOO COOL FOR SCHOOL": ("투쿨포스쿨",),
    "BEPLAIN": ("비플레인",),
    "DASIQUE": ("데이지크",),
    "PRIMERA": ("프리메라",),
    "KISS ME": ("키스미",),
    "COSNORI": ("코스노리",),
    "ROUND AROUND": ("라운드어라운드",),
    "HANYUL": ("한율",),
    "I'M FROM": ("아임프롬",),
    "OHUI": ("오휘",),
    "HANSKIN": ("한스킨",),
    "FATION": ("파티온",),
    "MAKEPREM": ("메이크프렘",),
    "ANESSA": ("아넷사",),
    "URBAN DECAY": ("어반디케이",),
    "SENKA": ("센카",),
    "MAYBELLINE NEW YORK": ("메이블린", "메이블린뉴욕",),
    "GIVERNY": ("지베르니",),
    "AVENE": ("아벤느",),
    "TWO SLASH FOUR": ("투슬래시포",),
    "NOONI": ("누니",),
    "TREEHUT": ("트리헛",),
    "NEUTROGENA": ("뉴트로지나",),
    "HATHERINE": ("해서린",),
    "DERMA:B": ("더마비",),
    "ILOVE": ("아이로베",),
    "MEDITHERAPY": ("메디테라피",),
    "GOONGBE": ("궁중비책",),
    "MOLETTE": ("모렛",),
    "GLINT": ("글린트",),
    "AROCELL": ("아로셀",),
    "JAVIN DE SEOUL": ("자빈드서울",),
    "ATOPALM": ("아토팜",),
    "HEART PERCENT": ("하트퍼센트",),
    "IPKN": ("입큰",),
    "CARE PLUS": ("케어플러스",),
    "ESSENHERB": ("에센허브",),
    "POND'S": ("폰즈",),
    "DEJAVU": ("데자뷰",),
    "EUCERIN": ("유세린",),
    "UNPA": ("언파",),
    "UIQ": ("유이크",),
    "SAMPAR": ("쌍빠",),
    "ROVECTIN": ("로벡틴",),
    "IDEAL FOR MEN": ("아이디얼포맨",),
    "CLARINS": ("클라랑스",),
    "MARY&MAY": ("마리엔메이", "메리앤메이",),
    "ARIUL": ("아리얼",),
    "ILSO": ("일소",),
    "EIIO": ("이아이오",),
    "MISE EN SCENE": ("미쟝센", "미장센",),
    "LUMIR": ("루미르",),
    "W.LAB": ("더블유랩",),
    "APRILSKIN": ("에이프릴스킨",),
    "포트레": ("포트레",),
    "LABNO": ("랩노",),
    "DOINGWHAT": ("두잉왓",),
    "ARITAUM": ("아리따움",),
    "9WISHES": ("나인위시스",),
    "ACROPASS": ("아크로패스",),
    "I'M MEME": ("아임미미",),
    "TOOQ": ("투크",),
    "HOLIKA HOLIKA": ("홀리카홀리카",),
    "HYAAH": ("히야",),
    "FRANZ": ("프란츠",),
    "CEZANNE": ("세잔느",),
    "WOODBURY": ("우드버리",),
    "자트인사이트": ("자트인사이트",),
    "MISSHA": ("미샤",),
    "NEOGEN": ("네오젠",),
    "ACNES": ("아크네스",),
    "BIODANCE": ("바이오던스",),
    "JANE IREDALE": ("제인아이어데일",),
    "DTRT": ("디티알티",),
}

# 브랜드 칸에 다르게 적힌 같은 브랜드
_다른_표기: dict[str, str] = {
    "SHINGMULNARA": "PLANTNARA",
}


def _다듬기(글: str | None) -> str:
    """글자와 숫자만 남기고 소문자로. "DR.G", "Dr G", "dr.g" 가 같아진다."""
    return re.sub(r"[^0-9a-z가-힣]", "", (글 or "").casefold())


_영문_키: dict[str, str] = {
    **{_다듬기(브랜드): 브랜드 for 브랜드 in BRANDS},
    **{_다듬기(다른): 브랜드 for 다른, 브랜드 in _다른_표기.items()},
}
_한글_키: dict[str, str] = {
    _다듬기(이름): 브랜드 for 브랜드, 이름들 in BRANDS.items() for 이름 in 이름들
}


def _나눈_표기(표기: str) -> set[tuple[str, ...]]:
    """정식 표기를 띄어 쓴 자리, 기호 자리에서 나눈 낱말들. "DR.G" 는 ("dr", "g"),
    "I'M FROM" 은 ("im", "from") 과 ("i", "m", "from")."""
    나눔들 = (표기.split(), re.split(r"[^0-9A-Za-z가-힣]+", 표기))
    return {tuple(_다듬기(낱말) for 낱말 in 나눔 if _다듬기(낱말)) for 나눔 in 나눔들}


# 여러 낱말로 쓴 영문 이름. 띄어 쓴 자리가 정식 표기의 띄어쓰기나 기호 자리와 같아야 찾는다.
# "I love" 를 한 낱말 이름 "ILOVE" 로 붙여 읽지 않게 하려는 것이다
_영문_낱말_키: dict[tuple[str, ...], str] = {
    낱말들: 브랜드
    for 표기, 브랜드 in [*((b, b) for b in BRANDS), *_다른_표기.items()]
    for 낱말들 in _나눈_표기(표기)
    if len(낱말들) > 1
}
# 긴 이름부터 본다. "바이오힐보" 를 "바이오힐" 보다 먼저 맞춘다
_한글_긴_순 = sorted(_한글_키, key=len, reverse=True)


def canonical(brand: str | None) -> str | None:
    """브랜드 칸의 값이나 한글 이름을 표의 브랜드로. 표에 없으면 None."""
    키 = _다듬기(brand)
    return _영문_키.get(키) or _한글_키.get(키)


def same(product_brand: str | None, brand: str) -> bool:
    """상품의 브랜드가 그 브랜드인지. 표에 없는 브랜드끼리는 다듬은 글자로 견준다."""
    return (canonical(product_brand) or _다듬기(product_brand)) == (canonical(brand) or _다듬기(brand))


def label(brand: str) -> str:
    """화면에 보일 이름. 한글 이름이 없으면 받은 값 그대로."""
    이름들 = BRANDS.get(canonical(brand) or "")
    return 이름들[0] if 이름들 else brand


def _영문에서(낱말들: list[str]) -> str | None:
    """이어진 낱말이 영문 이름과 같은지 본다.

    여러 낱말은 정식 표기의 띄어쓰기나 기호 자리에서 띄어 쓴 것만 본다("too cool for school",
    "dr g"). 낱말을
    아무렇게나 붙여 보면 "I love" 가 "ILOVE" 가 된다. 한 낱말은 붙여 쓴 이름과 견준다
    ("toocoolforschool", "DR.G").
    """
    for 길이 in (4, 3, 2):
        for 시작 in range(len(낱말들) - 길이 + 1):
            브랜드 = _영문_낱말_키.get(tuple(낱말들[시작:시작 + 길이]))
            if 브랜드:
                return 브랜드
    return next((_영문_키[낱말] for 낱말 in 낱말들 if 낱말 in _영문_키), None)


# 이름 뒤에 붙을 수 있는 조사. "맥에서", "퓌의"
_조사 = (
    "은", "는", "이", "가", "을", "를", "의", "에", "도", "만", "과", "와", "랑", "이랑",
    "로", "으로", "하고", "나", "이나", "에서", "에선", "에서는", "에서도",
)
# 제품을 가리키는 말. 뒤에 조사가 더 붙는다. "롬앤꺼는", "라네즈제품으로"
_가리키는_말 = ("꺼", "거", "것", "제품", "상품", "화장품", "브랜드", "뷰티")
# 붙여 쓴 제품 종류. "닥터지크림". 한 글자("밤")는 다른 말과 겹치기 쉬워 뺀다
_종류_이름 = {
    *(종류 for 종류들 in CATEGORY_TYPES.values() for 종류 in 종류들),
    *(이름 for 묶음들 in GROUPS.values() for 이름 in 묶음들),
    *SYNONYMS,
}


def _이거나(말들) -> str:
    return "|".join(map(re.escape, 말들))


_뒤에_붙는_말 = re.compile(
    rf"(?:{_이거나(_가리키는_말)})?(?:{_이거나(_조사)})?"
    rf"|(?:{_이거나(sorted(말 for 말 in _종류_이름 if len(말) > 1))})[가-힣]*"
)


def find(query: str | None) -> str | None:
    """질의에서 브랜드를 찾는다. 한글 이름을 먼저 보고, 없으면 영문 이름을 본다."""
    if not query:
        return None
    # 영문 이름은 기호를 낀다("ROM&ND", "DR.G"). 기호를 지우고 붙인 낱말로 본다
    영문_낱말들 = [
        _다듬기(낱말) for 낱말 in re.findall(r"[0-9A-Za-z][0-9A-Za-z.&:'+\-]*", query)
    ]
    영문 = _영문에서([낱말 for 낱말 in 영문_낱말들 if 낱말])

    한글: str | None = None
    for 낱말 in re.findall(r"[가-힣]+", query):
        for 이름 in _한글_긴_순:
            if not 낱말.startswith(이름):
                continue
            # "맥" 이 "맥주" 에서, "머지" 가 "머지않아" 에서 잡히지 않게
            if _뒤에_붙는_말.fullmatch(낱말[len(이름):]):
                한글 = _한글_키[이름]
                break
        if 한글:
            break

    return 한글 or 영문
