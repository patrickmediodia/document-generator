"""Maps the library's tables to classes, for every database."""

import sqlalchemy as sa
from sqlalchemy import orm
from sqlalchemy.ext import compiler

_GALLERY = "deleted_at IS NULL"
# A count of bytes may pass 32 bits.
_SIZE = sa.Integer().with_variant(sa.BigInteger(), "postgresql")


class _IsFingerprint(sa.ColumnElement[bool]):
    """That `sha256` is 64 hex digits, which each database says its own way."""

    inherit_cache = True


@compiler.compiles(_IsFingerprint, "sqlite")
def _in_sqlite(*_: object, **__: object) -> str:
    return "length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'"


@compiler.compiles(_IsFingerprint, "postgresql")
def _in_postgres(*_: object, **__: object) -> str:
    return "sha256 ~ '^[0-9a-f]{64}$'"


class Base(orm.MappedAsDataclass, orm.DeclarativeBase, repr=False, eq=False):
    """A row of a table. Printing one shows nothing that it holds."""


class File(Base):
    """A file that may be on the disk, saved before the file is."""

    __tablename__ = "files"
    __table_args__ = (sa.CheckConstraint(_IsFingerprint()),)

    sha256: orm.Mapped[str] = orm.mapped_column(sa.Text, primary_key=True)
    size: orm.Mapped[int] = orm.mapped_column(_SIZE)


class Person(Base):
    """One uploader, identified by their provider and subject."""

    __tablename__ = "people"
    __table_args__ = (sa.UniqueConstraint("issuer", "subject"),)

    id: orm.Mapped[str] = orm.mapped_column(sa.Text, primary_key=True)
    issuer: orm.Mapped[str] = orm.mapped_column(sa.Text)
    subject: orm.Mapped[str] = orm.mapped_column(sa.Text)
    name: orm.Mapped[str] = orm.mapped_column(sa.Text)


class Template(Base):
    """A template, in the gallery or the recycle bin.

    The columns about deleting are all empty in the gallery, and all filled in
    the recycle bin. `name_key` is the name as names are compared.
    """

    __tablename__ = "templates"
    __table_args__ = (
        sa.Index(
            "templates_uploaded_by",
            "uploaded_by",
            sqlite_where=sa.text("uploaded_by IS NOT NULL"),
            postgresql_where=sa.text("uploaded_by IS NOT NULL"),
        ),
        sa.CheckConstraint(
            "(deleted_at IS NULL) = (bin_days IS NULL)"
            " AND (deleted_at IS NULL) = (bin_day_counted IS NULL)"
        ),
        # Checked when a change is saved, so that a template and its version
        # can be added together.
        sa.ForeignKeyConstraint(
            ["id", "current_version"],
            ["versions.template_id", "versions.number"],
            name="templates_current_version",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        sa.Index(
            "templates_name_key",
            "name_key",
            unique=True,
            sqlite_where=sa.text(_GALLERY),
            postgresql_where=sa.text(_GALLERY),
        ),
        sa.Index(
            "templates_updated_at",
            "updated_at",
            "id",
            sqlite_where=sa.text(_GALLERY),
            postgresql_where=sa.text(_GALLERY),
        ),
    )

    id: orm.Mapped[str] = orm.mapped_column(sa.Text, primary_key=True)
    name: orm.Mapped[str] = orm.mapped_column(sa.Text)
    name_key: orm.Mapped[str] = orm.mapped_column(sa.Text)
    updated_at: orm.Mapped[str] = orm.mapped_column(sa.Text)
    current_version: orm.Mapped[int] = orm.mapped_column(sa.Integer)
    deleted_at: orm.Mapped[str | None] = orm.mapped_column(
        sa.Text, default=None
    )
    bin_days: orm.Mapped[int | None] = orm.mapped_column(
        sa.Integer, default=None
    )
    bin_day_counted: orm.Mapped[str | None] = orm.mapped_column(
        sa.Text, default=None
    )
    uploaded_by: orm.Mapped[str | None] = orm.mapped_column(
        sa.Text, sa.ForeignKey("people.id"), default=None
    )


class Version(Base):
    """One version of a template, with its file."""

    __tablename__ = "versions"
    __table_args__ = (sa.Index("versions_sha256", "sha256", unique=True),)

    template_id: orm.Mapped[str] = orm.mapped_column(
        sa.Text,
        sa.ForeignKey("templates.id", ondelete="CASCADE"),
        primary_key=True,
    )
    number: orm.Mapped[int] = orm.mapped_column(
        sa.Integer, primary_key=True, autoincrement=False
    )
    uploaded_at: orm.Mapped[str] = orm.mapped_column(sa.Text)
    fields: orm.Mapped[str] = orm.mapped_column(sa.Text)
    notices: orm.Mapped[str] = orm.mapped_column(sa.Text)
    sha256: orm.Mapped[str] = orm.mapped_column(
        sa.Text, sa.ForeignKey("files.sha256")
    )
