from rest_framework.pagination import PageNumberPagination


POSTS_PAGE_SIZE = 10


class PostPagination(PageNumberPagination):
    # ?page=2 gives the next page
    page_size = POSTS_PAGE_SIZE
