def cache_key(tenant_id, user_id):
    normalized_tenant = str(tenant_id).strip().lower()
    normalized_user = str(user_id).strip().lower()
    return f"{normalized_tenant}:{normalized_user}"