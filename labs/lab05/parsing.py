from bs4 import BeautifulSoup, Tag

CONTAINER_SELECTOR = "main#measurements"
CARD_SELECTOR = "article.measurement"
RAW_COLUMNS = (
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
)


class PageStructureError(ValueError):
    """На сторінці немає контейнера або карток спостережень."""


def _text(card: Tag, selector: str) -> str:
    element = card.select_one(selector)
    return element.get_text(" ", strip=True) if element is not None else ""


def _attribute(element: Tag | None, name: str) -> str:
    if element is None:
        return ""
    value = element.get(name)
    return value.strip() if isinstance(value, str) else ""


def parse_page(html: str, source_file: str) -> list[dict[str, object]]:
    """Перетворити HTML однієї сторінки на список первинних записів.

    Поля читаються лише всередині кожної картки main#measurements
    article.measurement; x і y залишаються рядками, відсутнє поле стає
    порожнім рядком.
    """
    soup = BeautifulSoup(html, "html.parser")
    container = soup.select_one(CONTAINER_SELECTOR)
    if container is None:
        raise PageStructureError(
            f"{source_file}: немає контейнера {CONTAINER_SELECTOR}"
        )
    cards = container.select(CARD_SELECTOR)
    if not cards:
        raise PageStructureError(
            f"{source_file}: немає карток {CARD_SELECTOR}"
        )
    return [
        {
            "source_file": source_file,
            "card_index": index,
            "record_id": _attribute(card, "data-id"),
            "observed_at": _attribute(card.select_one("time"), "datetime"),
            "group": _text(card, ".group"),
            "x": _text(card, ".x"),
            "y": _text(card, ".y"),
        }
        for index, card in enumerate(cards, start=1)
    ]
