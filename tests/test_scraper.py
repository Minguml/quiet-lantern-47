from scraper import YOUTUBE_ARTICLE_ID, assign_slugs, select_articles


def test_slugs_that_collide_get_the_article_id():
    articles = [
        {"id": 1, "title": "Setup"},
        {"id": 2, "title": "Setup!"},
        {"id": 3, "title": "Other"},
    ]
    assert assign_slugs(articles) == {1: "setup-1", 2: "setup-2", 3: "other"}


def test_selection_does_not_depend_on_api_order():
    articles = [{"id": id_} for id_ in (30, 10, YOUTUBE_ARTICLE_ID, 20)]
    expected = [YOUTUBE_ARTICLE_ID, 10]
    assert [a["id"] for a in select_articles(articles, 2)] == expected
    assert [a["id"] for a in select_articles(articles[::-1], 2)] == expected
    assert len(select_articles(articles, 0)) == 4
