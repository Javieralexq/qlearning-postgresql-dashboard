DROP TABLE IF EXISTS q_table;
DROP TABLE IF EXISTS entorno;

CREATE TABLE entorno (
    estado VARCHAR(10),
    accion VARCHAR(10),
    estado_siguiente VARCHAR(10),
    recompensa NUMERIC,
    PRIMARY KEY (estado, accion)
);

CREATE TABLE q_table (
    estado VARCHAR(10),
    accion VARCHAR(10),
    valor_q NUMERIC DEFAULT 0,
    PRIMARY KEY (estado, accion)
);

INSERT INTO entorno (estado, accion, estado_siguiente, recompensa) VALUES
('S0', 'a', 'S1',  2),
('S0', 'b', 'S2', -3),
('S1', 'b', 'S3', -1),
('S2', 'a', 'S1',  6),
('S2', 'b', 'S4', 10),
('S3', 'a', 'S1', -3),
('S3', 'b', 'S4',  6);

INSERT INTO q_table (estado, accion, valor_q)
SELECT estado, accion, 0 FROM entorno;

CREATE OR REPLACE PROCEDURE entrenar_q_learning(
    p_episodios INT DEFAULT 100,
    p_alpha NUMERIC DEFAULT 0.5,
    p_gamma NUMERIC DEFAULT 1.0,
    p_epsilon NUMERIC DEFAULT 0.3
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_ep INT;
    v_estado VARCHAR(10);
    v_accion VARCHAR(10);
    v_sig_estado VARCHAR(10);
    v_recompensa NUMERIC;
    v_q_actual NUMERIC;
    v_max_q_sig NUMERIC;
    v_nuevo_q NUMERIC;
    v_pasos INT;
BEGIN
    FOR v_ep IN 1..p_episodios LOOP
        v_estado := 'S0';
        v_pasos := 0;

        WHILE v_estado <> 'S4' AND v_pasos < 100 LOOP
            IF random() < p_epsilon THEN
                SELECT accion INTO v_accion
                FROM q_table WHERE estado = v_estado
                ORDER BY random() LIMIT 1;
            ELSE
                SELECT accion INTO v_accion
                FROM q_table WHERE estado = v_estado
                ORDER BY valor_q DESC, random() LIMIT 1;
            END IF;

            SELECT estado_siguiente, recompensa
            INTO v_sig_estado, v_recompensa
            FROM entorno
            WHERE estado = v_estado AND accion = v_accion;

            SELECT valor_q INTO v_q_actual
            FROM q_table
            WHERE estado = v_estado AND accion = v_accion;

            SELECT COALESCE(MAX(valor_q), 0) INTO v_max_q_sig
            FROM q_table WHERE estado = v_sig_estado;

            v_nuevo_q := (1 - p_alpha) * v_q_actual + p_alpha * (v_recompensa + p_gamma * v_max_q_sig);

            UPDATE q_table
            SET valor_q = ROUND(v_nuevo_q, 4)
            WHERE estado = v_estado AND accion = v_accion;

            v_estado := v_sig_estado;
            v_pasos := v_pasos + 1;
        END LOOP;
    END LOOP;
END;
$$;