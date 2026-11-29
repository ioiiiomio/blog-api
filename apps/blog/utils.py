from collections.abc import Callable

from django.utils.text import slugify

from apps.blog.models import Post


SLUG_MAX_LEN = Post._meta.get_field("slug").max_length
DUPLICATE_SUFFIX_START = 2
# used when the title has no letters or digits
EMPTY_SLUG_FALLBACK = "post"


def unique_slug(title: str, is_taken: Callable[[str], bool]) -> str:
    # my-post, my-post-2, my-post-3... (used by seed and by the api)
    base = slugify(title)[:SLUG_MAX_LEN].strip("-") or EMPTY_SLUG_FALLBACK
    slug = base
    suffix = DUPLICATE_SUFFIX_START

    while is_taken(slug):
        ending = f"-{suffix}"
        slug = base[: SLUG_MAX_LEN - len(ending)].strip("-") + ending
        suffix += 1

    return slug


def unique_post_slug(title: str) -> str:
    # checks the slugs that are already in the db
    return unique_slug(title, lambda slug: Post.objects.filter(slug=slug).exists())
