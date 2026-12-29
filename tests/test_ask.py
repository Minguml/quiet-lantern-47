from ask import add_citations


def test_adds_up_to_three_unique_urls():
    answer = add_citations("Do this.", ["u1", "u1", None, "u2", "u3", "u4"])
    assert answer == "Do this.\n\nArticle URL: u1\nArticle URL: u2\nArticle URL: u3"


def test_leaves_the_answer_alone_when_there_is_nothing_to_add():
    assert add_citations("Article URL: u1", ["u1"]) == "Article URL: u1"
    assert add_citations("I can only help with OptiSigns.", []) == "I can only help with OptiSigns."
