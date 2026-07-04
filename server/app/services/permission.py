"""Permission service: CRUD operations."""

from sqlalchemy.orm import Session

from app.models.permission import Permission


def get_permissions(db: Session, user_id: int | None = None) -> list[Permission]:
    """Get all permissions, optionally filtered by user_id."""
    q = db.query(Permission)
    if user_id is not None:
        q = q.filter(Permission.user_id == user_id)
    return q.order_by(Permission.id.desc()).all()


def get_permission_by_id(db: Session, permission_id: int) -> Permission | None:
    return db.query(Permission).filter(Permission.id == permission_id).first()


def create_permission(
    db: Session, user_id: int, system_key: str, access_level: str = "read"
) -> Permission:
    """Create a new permission entry for a user."""
    perm = Permission(user_id=user_id, system_key=system_key, access_level=access_level)
    db.add(perm)
    db.commit()
    db.refresh(perm)
    return perm


def update_permission(
    db: Session, perm: Permission, access_level: str
) -> Permission:
    """Update a permission's access level."""
    perm.access_level = access_level
    db.commit()
    db.refresh(perm)
    return perm


def delete_permission(db: Session, perm: Permission) -> None:
    """Delete a permission."""
    db.delete(perm)
    db.commit()
