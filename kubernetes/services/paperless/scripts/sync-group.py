from django.contrib.auth.models import Group, Permission
from django.db import transaction

# Global permissions for day-to-day document management. Object-level
# permissions still control access to individual documents and metadata.
models = (
    "correspondent",
    "customfield",
    "customfieldinstance",
    "document",
    "documenttype",
    "note",
    "savedview",
    "savedviewfilterrule",
    "storagepath",
    "tag",
    "uisettings",
)
codenames = {
    f"{action}_{model}"
    for model in models
    for action in ("add", "change", "delete", "view")
}
codenames.update(("view_paperlesstask", "change_paperlesstask"))

with transaction.atomic():
    permissions = list(
        Permission.objects.filter(
            content_type__app_label="documents",
            codename__in=codenames,
        )
    )
    missing = codenames - {permission.codename for permission in permissions}
    if missing:
        raise RuntimeError(f"Missing Paperless permissions: {sorted(missing)}")
    group, _ = Group.objects.get_or_create(name="Paperless Users")
    group.permissions.set(permissions)

print("Paperless Users group permissions reconciled")
