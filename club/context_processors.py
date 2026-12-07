def user_role_context(request):
    user = request.user
    role = 'guest'
    client_account = None
    admin_profile = None

    if user.is_authenticated:
        if user.is_superuser:
            role = 'owner'
        elif hasattr(user, 'admin_profile'):
            role = 'admin'
            admin_profile = user.admin_profile
        elif hasattr(user, 'client_account'):
            role = 'client'
            client_account = user.client_account

    return {
        'user_role': role,
        'client_account': client_account,
        'admin_profile': admin_profile,
    }
