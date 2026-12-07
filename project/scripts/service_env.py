"""Keep database/admin credentials out of the AI child process."""
def build_ai_environment(parent, file_values):
    result = {k: v for k, v in parent.items()
              if not k.upper().startswith(('DB_', 'MYSQL_'))}
    for key in ('AI_SERVICE_TOKEN', 'AI_PORT'):
        value = parent.get(key, file_values.get(key))
        if value is not None:
            result[key] = value
    return result
