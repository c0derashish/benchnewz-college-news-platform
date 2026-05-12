import uuid
from datetime import datetime

from sqlalchemy.dialects.postgresql import UUID as PGUUID

from services.config import IST
from services.extensions import db


UUID_TYPE = PGUUID(as_uuid=False)


def generate_uuid():
    return str(uuid.uuid4())


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(UUID_TYPE, primary_key=True, default=generate_uuid)
    name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(200), nullable=False)
    
    role = db.Column(db.String(20), default="user")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(IST))

    # Relationships
    posts = db.relationship("Post", backref="author", foreign_keys="Post.author_id", lazy=True)
    reviewed_posts = db.relationship("Post", backref="reviewer", foreign_keys="Post.reviewed_by", lazy=True)

    reactions = db.relationship("PostReaction", backref="user", lazy=True)
    comments = db.relationship("Comment", backref="user", lazy=True)

    followers = db.relationship(
        "Follow",
        foreign_keys="Follow.following_id",
        backref="following_user",
        lazy=True
    )

    following = db.relationship(
        "Follow",
        foreign_keys="Follow.follower_id",
        backref="follower_user",
        lazy=True
    )

class Post(db.Model):
    __tablename__ = "posts"

    id = db.Column(UUID_TYPE, primary_key=True, default=generate_uuid)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    link = db.Column(db.String(500), nullable=True)
    media_html = db.Column(db.Text, nullable=True)
    mediaType = db.Column(db.Text, nullable=True)
    author_id = db.Column(UUID_TYPE, db.ForeignKey("users.id"), nullable=False)
    reviewed_by = db.Column(UUID_TYPE, db.ForeignKey("users.id"), nullable=True)

    status = db.Column(db.String(20), default="pending")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(IST))

    # Relationships
    reactions = db.relationship("PostReaction", backref="post", lazy=True)
    comments = db.relationship("Comment", backref="post", lazy=True)

class PostReaction(db.Model):
    __tablename__ = "post_reactions"

    id = db.Column(UUID_TYPE, primary_key=True, default=generate_uuid)

    post_id = db.Column(UUID_TYPE, db.ForeignKey("posts.id"), nullable=False)
    user_id = db.Column(UUID_TYPE, db.ForeignKey("users.id"), nullable=False)

    reaction_type = db.Column(db.String(10), nullable=False)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(IST))

    __table_args__ = (
        db.UniqueConstraint('post_id', 'user_id', name='unique_user_post_reaction'),
    )

class Report(db.Model):
    id = db.Column(UUID_TYPE, primary_key=True, default=generate_uuid)

    post_id = db.Column(UUID_TYPE, db.ForeignKey("posts.id"), nullable=False)
    user_id = db.Column(UUID_TYPE, db.ForeignKey("users.id"), nullable=False)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(IST))

    __table_args__ = (
        db.UniqueConstraint('post_id', 'user_id', name='unique_report'),
    )

class Comment(db.Model):
    __tablename__ = "comments"

    id = db.Column(UUID_TYPE, primary_key=True, default=generate_uuid)

    post_id = db.Column(UUID_TYPE, db.ForeignKey("posts.id"), nullable=False)
    user_id = db.Column(UUID_TYPE, db.ForeignKey("users.id"), nullable=False)

    content = db.Column(db.Text, nullable=False)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(IST))

class Follow(db.Model):
    __tablename__ = "follows"

    id = db.Column(UUID_TYPE, primary_key=True, default=generate_uuid)

    follower_id = db.Column(UUID_TYPE, db.ForeignKey("users.id"), nullable=False)
    following_id = db.Column(UUID_TYPE, db.ForeignKey("users.id"), nullable=False)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(IST))

    __table_args__ = (
        db.UniqueConstraint('follower_id', 'following_id', name='unique_follow'),
    )

