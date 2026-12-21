"""A Creative page is built around one concept (World), and a concept drawn as illustrations gets its own art."""
import json

from chromaswarm.agents.creative_director import CreativeDirector, fallback, render
from chromaswarm.agents.llm import LLMError, reset_provider_health
from chromaswarm.developer.photo_bot import PhotoBot, photo_key
from chromaswarm.state_machine.pipeline_state import BuildMode, Domain, PipelineState

from test_creative_direction import proposal, state
from test_uploads import png

WORLD = {"metaphor": "Một con phố Hà Nội thập niên 90, mỗi cửa hàng là một kỷ niệm.",
         "signature": "Mở đầu bằng cả dãy phố; bấm vào một cửa hàng để bước vào bên trong.",
         "imagery": "illustration",
         "art_style": "warm gouache illustration, soft late afternoon light, muted earthy palette, slightly elevated street view",
         "scenes": ["a row of old shophouses on a quiet street with bicycles", "inside a tiny grocery shop with jars on wooden shelves"]}


class Replies:
    """Answers in turn; an exception in the list is raised for that call."""
    model = "fake-director"

    def __init__(self, *answers):
        self.answers, self.seen = list(answers), []

    def complete_json(self, system, user, images=None, max_tokens=1500):
        self.seen.append(json.loads(user))
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a


def with_world(p, **change):
    return {**proposal(p), "world": {**WORLD, **change}}


def test_the_concept_is_kept_and_written_into_the_direction():
    p = state()
    d = CreativeDirector(Replies(with_world(p)))(p)
    assert d["source"] == "model" and d["world"]["imagery"] == "illustration"
    doc = render(d)
    assert "### Concept" in doc and WORLD["signature"] in doc and "hình vẽ minh hoạ" in doc


def test_pictures_may_not_carry_words_or_logos():
    p = state()
    bad = with_world(p, scenes=["a shop front with the brand logo on the sign"])
    model = Replies(bad, with_world(p))
    d = CreativeDirector(model)(p)
    assert d["source"] == "model" and len(model.seen) == 2
    assert "logo" in json.dumps(model.seen[1]["validation_errors"])


def test_a_cut_off_answer_is_asked_again_instead_of_giving_up():
    p = state()
    model = Replies(LLMError("invalid JSON from model: Unterminated string"), with_world(p))
    d = CreativeDirector(model)(p)
    assert d["source"] == "model" and len(model.seen) == 2 and "previous_error" in model.seen[1]


def test_a_refused_key_stops_at_once():
    reset_provider_health()
    p = state()
    model = Replies(LLMError("Key AI không hợp lệ hoặc bị từ chối (lỗi 401)."), with_world(p))
    d = CreativeDirector(model)(p)
    assert d["source"] == "rules" and len(model.seen) == 1 and "401" in d["notice"]
    assert d["world"] is None  # the rules never invent a concept


def test_the_next_page_keeps_the_site_concept():
    p = state()
    p.creative_direction = CreativeDirector(Replies(with_world(p)))(p)
    p.selected_page = "catalog"
    other = {**fallback(p).model_dump(), "world": {**WORLD, "metaphor": "Một thứ khác hẳn."}}
    model = Replies(other)
    d = CreativeDirector(model)(p)
    assert model.seen[0]["site_world"]["metaphor"] == WORLD["metaphor"]
    assert d["world"]["metaphor"] == WORLD["metaphor"]


class NoText:
    def complete_json(self, *a, **k):
        raise AssertionError("an illustrated concept needs no photo search")


def test_an_illustrated_concept_draws_its_scenes_in_one_style(tmp_path):
    made = []

    def gen(brief, subjects, style=""):
        made.append((subjects, style))
        return [png(1600, 900), png(1200, 1500)]

    p = PipelineState(session_id="s-world", mode=BuildMode.CREATIVE, raw_prompt="không gian văn hóa phố cũ",
                      domain=Domain.OTHER, selected_page="landing")
    before = photo_key(p)
    p.creative_direction = {"page": "landing", "world": WORLD}
    assert photo_key(p) != before  # a new concept draws new art
    bot = PhotoBot(NoText(), NoText(), searcher=lambda q: [], fetcher=lambda c: [], generator=gen, root=tmp_path)
    photos = bot(p)
    assert made == [(WORLD["scenes"], WORLD["art_style"])]
    assert len(photos) == 2 and all(x["generated"] for x in photos)


def test_clone_never_uses_a_concept(tmp_path):
    p = PipelineState(session_id="s", mode=BuildMode.CLONE, raw_prompt="x", domain=Domain.OTHER)
    p.creative_direction = {"page": "landing", "world": WORLD}
    from chromaswarm.developer.photo_bot import world
    assert world(p) is None
