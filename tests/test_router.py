from mybot.router import ROUTE_CHAT, ROUTE_IMAGE, ROUTE_MEMORY_READ, ROUTE_MEMORY_WRITE, ROUTE_SEARCH, ROUTE_VIDEO, Router


def test_router_search_prefix() -> None:
    router = Router()
    decision = router.decide("搜索 Python dataclass")
    assert decision.route == ROUTE_SEARCH
    assert decision.payload == "Python dataclass"


def test_router_memory_write_prefix() -> None:
    router = Router()
    decision = router.decide("记住 我喜欢简洁回答")
    assert decision.route == ROUTE_MEMORY_WRITE
    assert decision.payload == "我喜欢简洁回答"


def test_router_memory_read_prefix() -> None:
    router = Router()
    decision = router.decide("回忆 回答风格")
    assert decision.route == ROUTE_MEMORY_READ
    assert decision.payload == "回答风格"


def test_router_default_chat() -> None:
    router = Router()
    decision = router.decide("今天天气如何")
    assert decision.route == ROUTE_CHAT


def test_router_image_prefix() -> None:
    router = Router()
    decision = router.decide("生成图片 一只在雨夜撑伞的狐狸")
    assert decision.route == ROUTE_IMAGE
    assert decision.payload == "一只在雨夜撑伞的狐狸"


def test_router_image_natural_phrase_send_picture() -> None:
    router = Router()
    decision = router.decide("给我发送图片：特朗普在白宫外唱歌的画面")
    assert decision.route == ROUTE_IMAGE
    assert decision.payload == "特朗普在白宫外唱歌的画面"


def test_router_video_prefix() -> None:
    router = Router()
    decision = router.decide("生成视频 海边日落延时摄影")
    assert decision.route == ROUTE_VIDEO
    assert decision.payload == "海边日落延时摄影"


def test_router_fuzzy_search_phrase() -> None:
    router = Router()
    decision = router.decide("可以，那请你为我搜索伊朗局势")
    assert decision.route == ROUTE_SEARCH
    assert decision.payload == "伊朗局势"


def test_router_fuzzy_retrieve_phrase() -> None:
    router = Router()
    decision = router.decide("请你为我检索一下伊朗局势怎么样吧")
    assert decision.route == ROUTE_SEARCH
    assert decision.payload == "伊朗局势"


def test_router_fuzzy_retrieve_phrase_strips_question_tail() -> None:
    router = Router()
    decision = router.decide("麻烦你帮我检索一下：OpenAI o3 是什么呀？")
    assert decision.route == ROUTE_SEARCH
    assert decision.payload == "OpenAI o3"


def test_router_memory_file_phrase() -> None:
    router = Router()
    decision = router.decide("查一下memory文件")
    assert decision.route == ROUTE_MEMORY_READ


def test_router_memory_read_natural_phrase() -> None:
    router = Router()
    decision = router.decide("回忆一下记忆吧")
    assert decision.route == ROUTE_MEMORY_READ
    assert decision.payload == ""


def test_router_memory_read_record_phrase() -> None:
    router = Router()
    decision = router.decide("查一下记录")
    assert decision.route == ROUTE_MEMORY_READ
    assert decision.payload == ""


def test_router_memory_read_natural_question() -> None:
    router = Router()
    decision = router.decide("你还记得我之前说过什么吗")
    assert decision.route == ROUTE_MEMORY_READ


def test_router_image_natural_request_without_prefix() -> None:
    router = Router()
    decision = router.decide("能不能给我做一张赛博风格夜景海报")
    assert decision.route == ROUTE_IMAGE
    assert "赛博风格夜景海报" in decision.payload


def test_router_ambiguous_multi_intent_falls_back_to_chat() -> None:
    router = Router()
    decision = router.decide("帮我搜索下机器人控制资料并画一张示意图")
    assert decision.route == ROUTE_CHAT
