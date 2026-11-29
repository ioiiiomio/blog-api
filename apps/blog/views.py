from functools import partial

from django.db import transaction
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticatedOrReadOnly
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.status import HTTP_200_OK, HTTP_201_CREATED, HTTP_204_NO_CONTENT
from rest_framework.viewsets import ViewSet

from django.db.models import Count, Prefetch, Q, QuerySet
from django.db.models.functions import Lower

from apps.blog.models import Category, Comment, Post, Tag
from apps.blog.pagination import PostPagination
from apps.blog.permissions import IsAuthorOrStaffCanDelete
from apps.blog.serializers import (
    CategorySerializer,
    CommentSerializer,
    PostDetailSerializer,
    PostListSerializer,
    PostWriteSerializer,
    TagSerializer,
)
from apps.blog.tasks import send_new_comment_email
from apps.common.mixins import ObjectMixin, ValidationMixin, CachedListMixin

CATEGORY_QUERY_PARAM = "category"
# only digits in /posts/id, so /posts/abcd is 404
ID_REGEX = r"\d+"
CACHE_TIMEOUT = 10 * 60
CATEGORIES_CACHE_KEY = "categories"
TAGS_CACHE_KEY = "tags"


class CategoryViewSet(CachedListMixin, ViewSet):
    # GET /categories, A/Z
    permission_classes = [AllowAny]
    serializer_class = CategorySerializer
    cache_key = CATEGORIES_CACHE_KEY
    cache_timeout = CACHE_TIMEOUT

    def get_queryset(self) -> QuerySet[Category]:
        return Category.objects.order_by(Lower("name"))

    #
    # def list(self, request: Request) -> Response:
    #     categories = Category.objects.order_by(Lower("name"))
    #     return Response(CategorySerializer(categories, many=True).data, status=HTTP_200_OK)


class TagViewSet(CachedListMixin, ViewSet):
    # GET /tags, A/Z
    permission_classes = [AllowAny]
    serializer_class = TagSerializer
    cache_key = TAGS_CACHE_KEY
    cache_timeout = CACHE_TIMEOUT

    def get_queryset(self) -> QuerySet[Tag]:
        return Tag.objects.order_by(Lower("name"))

    # def list(self, request: Request) -> Response:
    #     tags = Tag.objects.order_by(Lower("name"))
    #     return Response(TagSerializer(tags, many=True).data, status=HTTP_200_OK)


class PostViewSet(ObjectMixin, ValidationMixin, ViewSet):
    # reading: everyone, writing: logged users
    permission_classes = [IsAuthenticatedOrReadOnly, IsAuthorOrStaffCanDelete]
    lookup_value_regex = ID_REGEX

    def _posts_with_relations(self) -> QuerySet[Post]:

        return (
            Post.objects.select_related("author", "category")
            .prefetch_related(Prefetch("tags", queryset=Tag.objects.order_by(Lower("name"))))
            .annotate(comments_count=Count("comments"))
        )

    def _visible_to(self, request: Request) -> Q:
        # published posts + the user's own drafts, other drafts don't exist (404)
        visible = Q(status=Post.Status.PUBLISHED)
        # AnonymousUser can't be used in filter(), check it first
        if request.user.is_authenticated:
            visible |= Q(author=request.user)
        return visible

    def _post_response(self, post_id: int, status: int) -> Response:
        # the 1 post answer, used after create and update
        post = self._posts_with_relations().get(pk=post_id)
        return Response(PostDetailSerializer(post).data, status=status)

    def list(self, request: Request) -> Response:
        posts = (
            self._posts_with_relations()
            .filter(status=Post.Status.PUBLISHED)
            .order_by("-created_at", "-id")
        )
        category_slug = request.query_params.get(CATEGORY_QUERY_PARAM)
        if category_slug:
            # a slug that doesn't exist gives an empty list
            posts = posts.filter(category__slug=category_slug)

        paginator = PostPagination()
        page = paginator.paginate_queryset(posts, request, view=self)
        serializer = PostListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def create(self, request: Request) -> Response:
        serializer = self.get_valid_serializer(PostWriteSerializer, request.data)
        post = serializer.save(author=request.user)
        return self._post_response(post.pk, HTTP_201_CREATED)

    def retrieve(self, request: Request, pk: str) -> Response:
        posts = self._posts_with_relations().filter(self._visible_to(request))
        post = self.get_object_or_404(posts, pk=pk)
        return Response(PostDetailSerializer(post).data, status=HTTP_200_OK)

    def partial_update(self, request: Request, pk: str) -> Response:
        post = self.get_object_or_404(Post.objects.filter(self._visible_to(request)), pk=pk)
        # a plain ViewSet doesn't call has_object_permission() by itself
        self.check_object_permissions(request, post)

        serializer = self.get_valid_serializer(
            PostWriteSerializer, request.data, instance=post, partial=True
        )
        serializer.save()
        return self._post_response(post.pk, HTTP_200_OK)

    def destroy(self, request: Request, pk: str) -> Response:
        post = self.get_object_or_404(Post.objects.filter(self._visible_to(request)), pk=pk)
        self.check_object_permissions(request, post)
        post.delete()
        return Response(status=HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get", "post"], url_path="comments")
    def comments(self, request: Request, pk: str) -> Response:
        # any logged user may comment
        published_posts = Post.objects.filter(status=Post.Status.PUBLISHED)
        post = self.get_object_or_404(published_posts, pk=pk)

        if request.method == "GET":
            comments = (
                Comment.objects.filter(post=post)
                .select_related("author")
                .order_by("created_at", "id")
            )
            return Response(CommentSerializer(comments, many=True).data, status=HTTP_200_OK)

        serializer = self.get_valid_serializer(CommentSerializer, request.data)
        # serializer.save(post=post, author=request.user)
        comment = serializer.save(post=post, author=request.user)

        if post.author_id != request.user.id:
            # no email abt a comment on your own post
            transaction.on_commit(partial(send_new_comment_email.delay, comment.id))

        return Response(serializer.data, status=HTTP_201_CREATED)
