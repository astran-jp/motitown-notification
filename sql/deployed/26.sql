-- 運営会社変更のお知らせ。事業譲渡の実行（2026-12-01 0:00 日本時間）より前に流さない
-- 決めた時刻に出すなら、この SQL の代わりに介入の「全員へのお知らせ」（app.notice）に
-- 同じ URL と starts_at = 2026-12-01T00:00:00+09:00 を登録する（同じ URL の行は二重に作られない）
-- URLの設定 (以下全てで参照される)
SET @url = 'https://motitown.com/notification/26' COLLATE utf8mb4_unicode_ci;
-- すべてのユーザーに配信
-- (「削除されていない」かつ「BOTでない」かつ「直近3ヶ月以内にログインしたことがある」)
INSERT INTO `notices` (`user_id`, `title`, `url`, `app`, `created_at`, `updated_at`)
SELECT `id`, 'お知らせ', @url, 'motispi', NOW(), NOW()
FROM `users`
WHERE `deleted_at` IS NULL AND `is_bot` = FALSE
AND `last_logged_in_at` > DATE_SUB(NOW(), INTERVAL 3 MONTH);


INSERT INTO `notices` (`user_id`, `title`, `url`, `app`, `created_at`, `updated_at`)
SELECT `id`, 'お知らせ', @url, 'motitan', NOW(), NOW()
FROM `users`
WHERE `deleted_at` IS NULL AND `is_bot` = FALSE
AND `last_logged_in_at` > DATE_SUB(NOW(), INTERVAL 3 MONTH);
