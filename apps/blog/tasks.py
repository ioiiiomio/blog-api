from celery import shared_task
from django.core.mail import send_mail

from apps.blog.models import Comment

NEW_COMMENT_SUBJECT = 'New comment on "{title}"'
NEW_COMMENT_MESSAGE = "{first_name} {last_name} wrote:\n{body}"


@shared_task
def send_new_comment_email(comment_id: int) -> None:
    # the comment, it's author, the post and the post's author are in 1 query
    comment = Comment.objects.select_related("author", "post__author").filter(pk=comment_id).first()
    if comment is None:
        # is the comment was deleted before the worker took the task
        return

    post = comment.post

    send_mail(
        subject=NEW_COMMENT_SUBJECT.format(title=post.title),
        message=NEW_COMMENT_MESSAGE.format(
            first_name=comment.author.first_name,
            last_name=comment.author.last_name,
            body=comment.body,
        ),
        from_email=None,
        recipient_list=[post.author.email],
    )
