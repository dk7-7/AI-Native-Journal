-- PostgreSQL Row-Level Security (RLS) policies for defense-in-depth
-- Application sets `SET LOCAL app.current_user_id = '...'` and `SET LOCAL app.current_user_role = '...'`

ALTER TABLE content ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS content_isolation_policy ON content;
CREATE POLICY content_isolation_policy ON content
    USING (
        is_deleted = FALSE AND (
            status = 'published'
            OR author_id = current_setting('app.current_user_id', TRUE)
            OR current_setting('app.current_user_role', TRUE) IN ('admin', 'editor')
        )
    );

ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS notifications_owner_policy ON notifications;
CREATE POLICY notifications_owner_policy ON notifications
    USING (user_id = current_setting('app.current_user_id', TRUE));

ALTER TABLE notification_preferences ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS notification_prefs_owner_policy ON notification_preferences;
CREATE POLICY notification_prefs_owner_policy ON notification_preferences
    USING (user_id = current_setting('app.current_user_id', TRUE));

ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS documents_visibility_policy ON documents;
CREATE POLICY documents_visibility_policy ON documents
    USING (
        visibility = 'public'
        OR owner_id = current_setting('app.current_user_id', TRUE)
        OR (visibility = 'staff' AND current_setting('app.current_user_role', TRUE) IN ('editor', 'admin'))
        OR current_setting('app.current_user_role', TRUE) = 'admin'
    );

ALTER TABLE user_api_keys ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS api_keys_owner_policy ON user_api_keys;
CREATE POLICY api_keys_owner_policy ON user_api_keys
    USING (user_id = current_setting('app.current_user_id', TRUE));

ALTER TABLE refresh_tokens ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS refresh_tokens_owner_policy ON refresh_tokens;
CREATE POLICY refresh_tokens_owner_policy ON refresh_tokens
    USING (user_id = current_setting('app.current_user_id', TRUE));

ALTER TABLE passkey_credentials ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS passkeys_owner_policy ON passkey_credentials;
CREATE POLICY passkeys_owner_policy ON passkey_credentials
    USING (user_id = current_setting('app.current_user_id', TRUE));
