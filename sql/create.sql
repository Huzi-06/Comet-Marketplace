CREATE DATABASE IF NOT EXISTS CometMarketplace;
USE CometMarketplace;

CREATE TABLE USER (
  user_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  email VARCHAR(100) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  phone_number VARCHAR(20) DEFAULT NULL,
  role VARCHAR(10) NOT NULL DEFAULT 'student' CHECK (role IN ('student','admin')),
  account_status VARCHAR(10) NOT NULL DEFAULT 'active' CHECK (account_status IN ('active','suspended')),
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE CATEGORY (
  category_id INT AUTO_INCREMENT PRIMARY KEY,
  category_name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE LISTING (
  listing_id INT AUTO_INCREMENT PRIMARY KEY,
  seller_id INT NOT NULL,
  category_id INT NOT NULL,
  title VARCHAR(100) NOT NULL,
  description VARCHAR(1000) DEFAULT NULL,
  item_condition VARCHAR(10) NOT NULL DEFAULT 'Good' CHECK (item_condition IN ('New','Like New','Good','Fair','Poor')),
  price DECIMAL(10,2) NOT NULL CHECK (price >= 0),
  meetup_location VARCHAR(100) NOT NULL,
  status VARCHAR(10) NOT NULL DEFAULT 'Available' CHECK (status IN ('Available','Sold','Removed')),
  date_posted DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (seller_id) REFERENCES USER(user_id) ON DELETE CASCADE,
  FOREIGN KEY (category_id) REFERENCES CATEGORY(category_id) ON DELETE RESTRICT
);

CREATE TABLE OFFER (
  offer_id INT AUTO_INCREMENT PRIMARY KEY,
  listing_id INT NOT NULL,
  buyer_id INT NOT NULL,
  offer_amount DECIMAL(10,2) NOT NULL CHECK (offer_amount > 0),
  offer_status VARCHAR(10) NOT NULL DEFAULT 'pending' CHECK (offer_status IN ('pending','accepted','rejected')),
  offer_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (listing_id) REFERENCES LISTING(listing_id) ON DELETE CASCADE,
  FOREIGN KEY (buyer_id) REFERENCES USER(user_id) ON DELETE CASCADE
);

CREATE TABLE `TRANSACTION` (
  transaction_id INT AUTO_INCREMENT PRIMARY KEY,
  offer_id INT NOT NULL UNIQUE,
  listing_id INT NOT NULL UNIQUE,
  buyer_id INT NOT NULL,
  transaction_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (offer_id) REFERENCES OFFER(offer_id) ON DELETE RESTRICT,
  FOREIGN KEY (listing_id) REFERENCES LISTING(listing_id) ON DELETE RESTRICT,
  FOREIGN KEY (buyer_id) REFERENCES USER(user_id) ON DELETE RESTRICT
);

CREATE TABLE FEEDBACK (
  feedback_id INT AUTO_INCREMENT PRIMARY KEY,
  transaction_id INT NOT NULL,
  reviewer_id INT NOT NULL,
  reviewee_id INT NOT NULL,
  rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment VARCHAR(500) DEFAULT NULL,
  feedback_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (transaction_id, reviewer_id),
  CHECK (reviewer_id <> reviewee_id),
  FOREIGN KEY (transaction_id) REFERENCES `TRANSACTION`(transaction_id) ON DELETE RESTRICT,
  FOREIGN KEY (reviewer_id) REFERENCES USER(user_id) ON DELETE RESTRICT,
  FOREIGN KEY (reviewee_id) REFERENCES USER(user_id) ON DELETE RESTRICT
);

CREATE TABLE REPORT (
  report_id INT AUTO_INCREMENT PRIMARY KEY,
  listing_id INT NOT NULL,
  reporter_id INT NOT NULL,
  reason VARCHAR(30) NOT NULL CHECK (reason IN ('Prohibited item','Scam','Inappropriate content','Other')),
  description VARCHAR(500) DEFAULT NULL,
  report_status VARCHAR(10) NOT NULL DEFAULT 'pending' CHECK (report_status IN ('pending','resolved','dismissed')),
  report_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  reviewed_by INT DEFAULT NULL,
  resolved_date DATETIME DEFAULT NULL,
  CHECK ((report_status = 'pending' AND reviewed_by IS NULL AND resolved_date IS NULL)
      OR (report_status IN ('resolved','dismissed') AND reviewed_by IS NOT NULL AND resolved_date IS NOT NULL)),
  FOREIGN KEY (listing_id) REFERENCES LISTING(listing_id) ON DELETE RESTRICT,
  FOREIGN KEY (reporter_id) REFERENCES USER(user_id) ON DELETE RESTRICT,
  FOREIGN KEY (reviewed_by) REFERENCES USER(user_id) ON DELETE RESTRICT
);
