"""케어 안내 제목이 초미세먼지 등급과 어긋나지 않는지 확인한다."""
import pytest

from services.iot.care_rules import build_brief


@pytest.mark.parametrize("outdoor, headline", [
    ({"pm25": 15}, "특별히 주의할 점은 없습니다."),
    ({"pm25": 16}, "미세먼지가 보통입니다."),
    ({"pm25": 35}, "미세먼지가 보통입니다."),
    ({"pm25": 36}, "미세먼지가 많습니다."),
    ({"pm25": 20, "uv_index": 6}, "자외선이 강합니다."),
    ({"pm25": 36, "uv_index": 6}, "자외선이 강하고 미세먼지가 많습니다."),
    ({"pm25": 20, "humidity": 30}, "공기가 건조합니다."),
])
def test_제목은_초미세먼지_등급을_따른다(outdoor, headline):
    assert build_brief(outdoor, []).headline == headline


def test_보통이어도_세안_안내는_남는다():
    assert build_brief({"pm25": 20}, []).lines == ["귀가 후 평소보다 꼼꼼히 세안하시면 좋습니다."]
