USE CometMarketplace;

CREATE OR REPLACE VIEW v_available_listings AS
SELECT l.listing_id, l.title, c.category_name, u.name AS seller_name,
       l.item_condition, l.price, l.meetup_location, l.date_posted
FROM LISTING l
JOIN CATEGORY c ON l.category_id = c.category_id
JOIN USER u ON l.seller_id = u.user_id
WHERE l.status = 'Available';

CREATE OR REPLACE VIEW v_seller_ratings AS
SELECT u.user_id, u.name, ROUND(AVG(f.rating), 2) AS avg_rating, COUNT(*) AS review_count
FROM FEEDBACK f
JOIN USER u ON f.reviewee_id = u.user_id
GROUP BY u.user_id, u.name;

CREATE OR REPLACE VIEW v_pending_reports AS
SELECT r.report_id, l.title AS listing_title, u.name AS reporter, r.reason, r.report_date
FROM REPORT r
JOIN LISTING l ON r.listing_id = l.listing_id
JOIN USER u ON r.reporter_id = u.user_id
WHERE r.report_status = 'pending';
