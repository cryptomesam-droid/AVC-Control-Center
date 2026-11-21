ALTER TABLE nodes ALTER COLUMN proxy_url TYPE VARCHAR(1000);  -- encrypted values are longer; run on pre-existing databases
