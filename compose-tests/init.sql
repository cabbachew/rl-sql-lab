CREATE TABLE customers(
    id SERIAL PRIMARY KEY,
    name TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

INSERT INTO customers(name)
VALUES ('Ada Lovelace'), ('Alan Turing'), ('Grace Hopper');