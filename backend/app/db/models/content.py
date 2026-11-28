import enum
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Boolean, DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ContentStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    PUBLISHED = "published"
    REJECTED = "rejected"
    ARCHIVED = "archived"


class Content(Base):
    __tablename__ = "content"
    __table_args__ = (Index("ix_content_status_updated", "status", "updated_at"),)

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    subtitle: Mapped[Optional[str]] = mapped_column(String(400), nullable=True)
    slug: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    body_html: Mapped[str] = mapped_column(Text, default="", nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cover_image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    cover_image_alt: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    cover_image_caption: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    cover_image_width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cover_image_height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cover_image_blur: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cover_image_credit: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[ContentStatus] = mapped_column(
        Enum(ContentStatus, native_enum=False), default=ContentStatus.DRAFT, nullable=False
    )
    category_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    author_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_by_agent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    publish_when_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    read_time_minutes: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    content_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    ai_summary_bullets: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True)
    embedding: Mapped[Optional[List[float]]] = mapped_column(
        JSON().with_variant(Vector(768), "postgresql"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    published_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)

    tags: Mapped[List["ContentTag"]] = relationship(
        "ContentTag", back_populates="content", cascade="all, delete-orphan", lazy="selectin"
    )
    versions: Mapped[List["ContentVersion"]] = relationship(
        "ContentVersion", back_populates="content", cascade="all, delete-orphan", lazy="selectin"
    )


class ContentTag(Base):
    __tablename__ = "content_tags"

    content_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("content.id", ondelete="CASCADE"), primary_key=True
    )
    tag: Mapped[str] = mapped_column(String(64), primary_key=True)

    content: Mapped["Content"] = relationship("Content", back_populates="tags")


class ContentVersion(Base):
    __tablename__ = "content_versions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    content_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("content.id", ondelete="CASCADE"), index=True, nullable=False
    )
    body_html: Mapped[str] = mapped_column(Text, nullable=False)
    edited_by: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    content: Mapped["Content"] = relationship("Content", back_populates="versions")
