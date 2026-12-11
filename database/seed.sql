-- Sample data. Safe to run more than once.
INSERT INTO users (name, email, password_hash, role) VALUES
  ('Zouqee Super Admin', 'superadmin@zouqee.com', 'scrypt:32768:8:1$placeholder$superadmin', 'superadmin'),
  ('Zouqee Store Admin', 'admin@zouqee.com', 'scrypt:32768:8:1$placeholder$admin', 'admin'),
  ('Ayesha Khan', 'customer@gmail.com', 'scrypt:32768:8:1$placeholder$customer', 'customer')
ON CONFLICT (email) DO NOTHING;

INSERT INTO products (name, category, subcategory, price, discount_percent, is_new_arrival, description, image_filename, sizes) VALUES
  ('Ivory Tassel Kaftan Set', 'women', 'Pret', 6490, 10, 0, 'Relaxed ivory cotton kaftan with handcrafted tassels.', 'uploaded_media_1_1796889419958.png', 'S,M,L,XL'),
  ('Lilac Organza Embroidered Suit', 'women', 'Luxury Pret', 11990, 15, 1, 'Lilac ensemble with floral organza dupatta.', 'uploaded_media_3_1796889419958.jpg', 'S,M,L'),
  ('Obsidian Textured Kurta', 'men', 'Formal Kurta', 5490, 10, 0, 'Deep black textured cotton kurta.', 'uploaded_media_6_1796889419958.png', 'S,M,L,XL'),
  ('Irish Linen Farshi Kurta', 'men', 'Signature Linen', 8490, 15, 1, 'Irish linen Farshi look in warm ivory.', 'uploaded_media_8_1796889419958.jpg', 'M,L,XL');