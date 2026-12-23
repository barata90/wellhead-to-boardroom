-- A site manager reads the sites listed for them. Everybody else who got into the database reads every site.
CREATE FUNCTION [security].[can_read_site] (@site_id VARCHAR(3))
RETURNS TABLE WITH SCHEMABINDING AS
RETURN SELECT 1 AS allowed
       WHERE IS_ROLEMEMBER('site_manager') = 0
          OR EXISTS (SELECT 1 FROM security.user_site u WHERE u.user_name = USER_NAME() AND u.site_id = @site_id);
GO
