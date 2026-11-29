# README
## Hi! This is Zhaniya's Django project repo
This is a Django 2026 class project repository. It's a blog API with posts, comments, categories and tags. All related details will be specified here

### Project ERD
![ERD](docs/erd.drawio.png)

### How to run the project
1) Create a venv and install the requirements:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements/dev.txt
```
2) Create the settings/.env file:
```
BLOG_ENV_ID=local
BLOG_SECRET_KEY=any-secret-key
BLOG_ALLOWED_HOSTS=localhost,127.0.0.1
BLOG_REDIS_URL=redis://localhost:6379/0
```
3) Start Redis (see [Redis and Celery](#redis-and-celery)), then run the migrations, fill the db and create the superuser:
```bash
python3 manage.py migrate
python3 manage.py seed
python3 manage.py createsuperuser
```
4) Run the server, and the Celery worker in a second terminal:
```bash
python3 manage.py runserver
celery -A settings worker --loglevel=info
```

### To create the superuser:
1) Run: python3 manage.py createsuperuser
2) Then enter the required credentials for email, first/last names, password
3) Superuser created!

### To enter the admin panel:
1) Run: python3 manage.py runserver
2) go to the: http://127.0.0.1:8000/admin/
3) Enter credentials (login is by email)

## API
All URLs start with `/api/auths/v1/` or `/api/blog/v1/` and have no `/` at the end.

| Method   | URL                                | Who                 | What it does                                                         |
|----------|------------------------------------|---------------------|----------------------------------------------------------------------|
| `POST`   | `/api/auths/v1/users/register`     | everyone            | Creates a user, answers `id`, `email`, `first_name`, `last_name`     |
| `POST`   | `/api/auths/v1/users/login`        | everyone            | Email + password → the user in the body, the tokens in the headers   |
| `POST`   | `/api/auths/v1/token/refresh`      | everyone            | `{"refresh": "..."}` → a new access token in the header              |
| `GET`    | `/api/auths/v1/users/me`           | logged in           | Your profile                                                         |
| `PATCH`  | `/api/auths/v1/users/me`           | logged in           | Changes your `first_name` and `last_name`                            |
| `GET`    | `/api/blog/v1/categories`          | everyone            | All categories, A → Z (cached in Redis for 10 minutes)               |
| `GET`    | `/api/blog/v1/tags`                | everyone            | All tags, A → Z (cached in Redis for 10 minutes)                     |
| `GET`    | `/api/blog/v1/posts`               | everyone            | Published posts, newest first, 10 per page, `?page=2`, `?category=<slug>` |
| `POST`   | `/api/blog/v1/posts`               | logged in           | Creates a post, the author is you                                    |
| `GET`    | `/api/blog/v1/posts/<id>`          | everyone            | One post, a draft only for its author                                |
| `PATCH`  | `/api/blog/v1/posts/<id>`          | the author          | Changes the post                                                     |
| `DELETE` | `/api/blog/v1/posts/<id>`          | the author or staff | Deletes the post                                                     |
| `GET`    | `/api/blog/v1/posts/<id>/comments` | everyone            | Comments of a published post, oldest first                           |
| `POST`   | `/api/blog/v1/posts/<id>/comments` | logged in           | Adds a comment, the author of the post gets an email                 |

Status codes: `200` read or changed,
`201` created, `204` deleted, 
`400` wrong data, `401` no token or a bad/old token, 
`403` logged in but not allowed, 
`404` not found (also another user's draft).

### How to get a token
1) Log in (or register first). The seed users have the password `SeedPass123!`:

2) The tokens are in the **response headers**, not in the body:
```
HTTP/1.1 200 OK
X-Access-Token: eyJhbGciOiJIUzI1NiIs...
X-Refresh-Token: eyJhbGciOiJIUzI1NiIs...

{"id": 7, "email": "...", "first_name": "...", "last_name": "..."}
```
3) Send the access token in every request:
```
Authorization: Bearer <access token>
```
4) The access token lives 15 minutes, the refresh token 1 day. When the access token is old (`401`), get a new one:

The new access token is in the `X-Access-Token` header.

### Postman
Import `docs/blog-api.postman_collection.json`. Run **Login** first: its test script saves the tokens from the headers into the collection variables, and all other requests use them. **Create post** saves the new post id into `{{post_id}}`.

## Redis and Celery
Redis is the cache for categories and tags, and the queue (broker) for Celery.
Celery sends an email to the author of a post when someone else comments on it. Emails are only printed in the worker terminal (console email backend), nothing is really sent.

### 1. Start Redis

Check it: `redis-cli ping` (with Docker: `docker exec -it blog-redis redis-cli ping`) must answer `PONG`.
The address is `BLOG_REDIS_URL` in `settings/.env`.

### 2. Start the worker
In a second terminal (with the venv on), run what your system needs
The worker doesn't reload the code, restart it (`Ctrl+C`) after you change `tasks.py`.

### Check the cache
The first request to `/categories` makes 1 SQL query, the next ones make 0 until the cache time (10 minutes) is over.

### Check the email
Log in as one user and comment on a published post of another user. The `201` answer comes at once, and the email appears in the **worker** terminal:
```
Subject: New comment on "Why Django signals are tricky"
From: noreply@blog.local
To: <the post author's email>

Emily Johnson wrote:

Great post!
```
A comment on your own post sends no email.

## Seeding
The seed command fills the db with fake users, categories, tags, posts and comments (made with Faker).

Run:
```bash
python3 manage.py seed
```

Arguments:

| Argument     | Default | Description                         |
|--------------|---------|-------------------------------------|
| `--users`    | `20`    | Number of users to create           |
| `--posts`    | `100`   | Number of posts to create           |
| `--comments` | `500`   | Number of comments to create        |
| `--clear`    | off     | Delete existing data before seeding |

Example:
```
$ python3 manage.py seed --users 50 --posts 300 --comments 1500
Users:       50 created
Categories:  10 created
Tags:        21 created
Posts:      300 created
Comments:  1500 created
Done in 0.37 seconds
```

Some notes:
- All seeded users have the same password: SeedPass123!
- Some users are inactive and a few are staff
- About 70% of posts are published and 30% are drafts, some posts have no category, each post has 0-5 tags
- Comments are added only to published posts
- You can run seed many times, it won't create the same categories and tags again
- --clear deletes everything except superusers, so you don't lose your admin account
- If something is wrong (negative number, no users, no published posts) the command shows an error and saves nothing

## Queries
50 Django ORM queries are in `apps/blog/queries.py` (one function per query, the `QUERIES` dict at the bottom maps a number to a function).
The `queries` command runs them and shows the result and how many SQL queries were made.

Fill the db first:
```bash
python3 manage.py seed --clear
```

| Run                                          | What it does                                    |
|----------------------------------------------|-------------------------------------------------|
| `python3 manage.py queries`                  | Runs all queries except 40-44 (they change data) |
| `python3 manage.py queries --number 31`      | Runs only query 31, works for 40-44 too         |
| `python3 manage.py queries --number 6 --sql` | Also shows the SQL                              |

Example:
```
$ python3 manage.py queries --number 31
#31 categories_with_post_count — 1 SQL query
  Cyber Security {'post_count': 13}
  C++ {'post_count': 12}
  Career {'post_count': 11}
  JavaScript {'post_count': 11}
  DevOps {'post_count': 9}
  (10 rows)

$ python3 manage.py queries --number 6 --sql
#6 has_drafts — 1 SQL query
SELECT 1 AS "a" FROM "blog_post" WHERE "blog_post"."status" = 'draft' LIMIT 1
  True
```

Some notes:
- Lists and querysets show the first 5 rows and the total count, objects also show their annotate() values
- Queries with arguments (slug, email, days...) get sample values from `QUERY_ARGUMENTS` in the command, values from the db are read before counting starts
- Every read query makes 1 SQL query, 46 and 47 make 2 (prefetch_related)
- 40-44 change the data, run `python3 manage.py seed --clear` after them
- Query 26 is always empty and query 24 shows about 30% of posts, this checks the seed dates

## Admin
The admin panel is made with Django Unfold.

What's there:
- Pink theme, Local/Production badge and links to github and unfold docs
- Ctrl+K (Cmd+K on mac) to search everything
- Sidebar with Dashboard, Content (posts, comments, categories, tags) and Users & Access (only for superusers)
- Posts has a counter with the number of drafts

### Dashboard
Shows the number of users, published posts, drafts and comments, a chart of posts per category, top 5 authors and how many posts are published vs drafts.

![Dashboard](docs/screenshots/dashboard-1.png)
![Dashboard](docs/screenshots/dashboard-2.png)

### Posts
- All / Published / Drafts tabs at the top
- Status labels, tags dropdown, number of comments
- Filters by status, category, tags, author and date
- Click on the arrow in a row to see the comments of the post
- Actions: publish / move to drafts, publish or unpublish one post, publish all drafts, open comments, save & publish
- The edit page has tabs (Content, Classification, Meta), a text editor for the body and the comments in a separate tab

![Posts](docs/screenshots/posts.png)
![Posts filters](docs/screenshots/posts-filter.png)
![Post edit](docs/screenshots/posts-edit.png)

### Users
- Initials, name and email in one column
- Active and staff labels, number of posts
- Filters by active and staff
- Activate / deactivate selected users
- The edit page has tabs (Personal info, Permissions, Important dates), the password can be changed here too

![Users](docs/screenshots/users-1.png)
![Users](docs/screenshots/users-2.png)
![User edit](docs/screenshots/users-profile.png)

### Comments, Categories, Tags
- Comments: search, filters by post, author and date, the post and author are picked with search
- Categories and tags: search, number of posts, the slug fills in by itself
- Click on the arrow in a category row to see its posts