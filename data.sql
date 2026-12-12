CREATE DATABASE IF NOT EXISTS gophers
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE gophers;

CREATE TABLE IF NOT EXISTS drivers (
  id INT NOT NULL AUTO_INCREMENT,
  full_name VARCHAR(80) NOT NULL,
  email VARCHAR(255) NOT NULL,
  password_hash VARCHAR(256) NOT NULL,
  route_name VARCHAR(100) NULL,
  fare_amount INT NULL,
  PRIMARY KEY (id),
  KEY ix_drivers_id (id),
  UNIQUE KEY ix_drivers_email (email)
) ENGINE=InnoDB
  DEFAULT CHARACTER SET=utf8mb4
  COLLATE=utf8mb4_unicode_ci;
