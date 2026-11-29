from typing import Any

from rest_framework.serializers import IntegerField, ModelSerializer

from apps.auths.models import User
from apps.blog.models import Category, Comment, Post, Tag
from apps.blog.utils import unique_post_slug


class AuthorSerializer(ModelSerializer):
    # the author of a post or a comment, inside other objects

    class Meta:
        model = User
        fields = ("id", "first_name", "last_name")


class CategorySerializer(ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")


class TagSerializer(ModelSerializer):
    class Meta:
        model = Tag
        fields = ("id", "name", "slug")


class PostListSerializer(ModelSerializer):
    # one post in the list: objects instead of ids

    author = AuthorSerializer(read_only=True)
    category = CategorySerializer(read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    # comes from annotate(), it is not a model field
    comments_count = IntegerField(read_only=True)

    class Meta:
        model = Post
        fields = (
            "id",
            "title",
            "slug",
            "author",
            "category",
            "tags",
            "comments_count",
            "created_at",
        )


class PostDetailSerializer(PostListSerializer):
    # one post: the list fields + body and updated_at

    class Meta(PostListSerializer.Meta):
        fields = (*PostListSerializer.Meta.fields, "body", "updated_at")


class PostWriteSerializer(ModelSerializer):
    # input for post and patch apis: category and tags are ids,
    # the answer is made with PostDetailSerializer

    class Meta:
        model = Post
        fields = ("title", "body", "category", "tags", "status")

    def create(self, validated_data: dict[str, Any]) -> Post:
        # the author comes from save(author=...), the slug is made from the title
        validated_data["slug"] = unique_post_slug(validated_data["title"])
        return super().create(validated_data)


class CommentSerializer(ModelSerializer):
    # the client sends only body, the author is request.user

    author = AuthorSerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ("id", "author", "body", "created_at")
        read_only_fields = ("id", "created_at")
