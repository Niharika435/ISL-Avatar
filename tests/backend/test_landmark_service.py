from backend.app.signs.landmark_service import load_sign_landmarks


def test_hello_landmarks_load():
    result = load_sign_landmarks("Hello")

    assert result["sign"] == "Hello"
    assert result["source"] == "mmpose"
    assert result["layout"] == "coco_wholebody_133"
    assert result["frames"] > 0

    assert len(result["body"]) == result["frames"]
    assert len(result["left_hand"]) == result["frames"]
    assert len(result["right_hand"]) == result["frames"]

    assert len(result["body"][0]) == 17
    assert len(result["left_hand"][0]) == 21
    assert len(result["right_hand"][0]) == 21

    assert len(result["body"][0][0]) == 3
