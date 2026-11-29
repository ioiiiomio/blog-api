from typing import Any, TypeVar

from django.core.cache import cache
from rest_framework import status
from rest_framework.generics import get_object_or_404
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from django.db.models import Model, QuerySet


ModelT = TypeVar("ModelT", bound=Model)


class ObjectMixin:
    # find the obj, otherwise 404
    def get_object_or_404(self, queryset: QuerySet[ModelT], **filters: Any) -> ModelT:
        # bad id like abcd also fires 404, not 500
        return get_object_or_404(queryset, **filters)


class ValidationMixin:
    # check the data or 404
    request: Request

    def get_valid_serializer(
        self,
        serializer_class: type[BaseSerializer],
        data: Any,
        instance: Model | None = None,
        partial: bool = False,
    ) -> BaseSerializer:
        serializer = serializer_class(
            instance=instance,
            data=data,
            partial=partial,
            context={"request": self.request},
        )
        serializer.is_valid(raise_exception=True)  # wrong data -> 400 automatically
        return serializer


class CachedListMixin:
    # list() that answers from the cache, reads db only when cache is empty
    cache_key: str
    cache_timeout: int
    serializer_class: type[BaseSerializer]

    def get_queryset(self) -> QuerySet:
        raise NotImplementedError

    def list(self, request: Request) -> Response:
        data = cache.get(self.cache_key)
        if data is None:
            # a list of dicts goes to cache, not a QuerySet
            data = self.serializer_class(self.get_queryset(), many=True).data
            cache.set(self.cache_key, data, self.cache_timeout)
        return Response(data, status=status.HTTP_200_OK)
