CREATE TABLE beneficios (
	id INTEGER NOT NULL, 
	nome VARCHAR NOT NULL, 
	descricao TEXT, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_beneficios_id ON beneficios (id);

CREATE TABLE candidatos (
	id INTEGER NOT NULL, 
	nome VARCHAR NOT NULL, 
	email VARCHAR NOT NULL, 
	telefone VARCHAR, 
	cidade VARCHAR, 
	estado VARCHAR(2), 
	data_nascimento DATE, 
	curriculo_path VARCHAR, 
	PRIMARY KEY (id), 
	UNIQUE (email)
);

CREATE INDEX ix_candidatos_id ON candidatos (id);

CREATE TABLE empresas (
	id INTEGER NOT NULL, 
	nome VARCHAR NOT NULL, 
	cnpj VARCHAR, 
	setor VARCHAR NOT NULL, 
	descricao TEXT, 
	cidade VARCHAR NOT NULL, 
	estado VARCHAR(2) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_empresas_id ON empresas (id);

CREATE TABLE requisitos (
	id INTEGER NOT NULL, 
	descricao TEXT NOT NULL, 
	nivel VARCHAR(11) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_requisitos_id ON requisitos (id);

CREATE TABLE usuarios (
	id INTEGER NOT NULL, 
	nome VARCHAR NOT NULL, 
	email VARCHAR NOT NULL, 
	senha_hash VARCHAR NOT NULL, 
	perfil VARCHAR(12) NOT NULL, 
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_usuarios_email ON usuarios (email);

CREATE INDEX ix_usuarios_id ON usuarios (id);

CREATE TABLE vagas (
	id INTEGER NOT NULL, 
	titulo VARCHAR NOT NULL, 
	local VARCHAR NOT NULL, 
	descricao TEXT, 
	salario FLOAT, 
	modalidade VARCHAR(10) NOT NULL, 
	horario VARCHAR, 
	tipo_contrato VARCHAR(10) NOT NULL, 
	publico_alvo VARCHAR(9), 
	vaga_pcd BOOLEAN, 
	status VARCHAR(9), 
	data_publicacao DATE, 
	data_abertura DATE, 
	data_fechamento DATE, 
	quantidade_vagas INTEGER, 
	empresa_id INTEGER NOT NULL, 
	recrutador_id INTEGER, 
	PRIMARY KEY (id), 
	FOREIGN KEY(empresa_id) REFERENCES empresas (id), 
	FOREIGN KEY(recrutador_id) REFERENCES usuarios (id)
);

CREATE INDEX ix_vagas_id ON vagas (id);

CREATE TABLE candidaturas (
	id INTEGER NOT NULL, 
	candidato_id INTEGER NOT NULL, 
	vaga_id INTEGER NOT NULL, 
	data_candidatura DATE, 
	status VARCHAR(10), 
	PRIMARY KEY (id), 
	FOREIGN KEY(candidato_id) REFERENCES candidatos (id), 
	FOREIGN KEY(vaga_id) REFERENCES vagas (id)
);

CREATE INDEX ix_candidaturas_id ON candidaturas (id);

CREATE TABLE vaga_beneficio (
	vaga_id INTEGER NOT NULL, 
	beneficio_id INTEGER NOT NULL, 
	PRIMARY KEY (vaga_id, beneficio_id), 
	FOREIGN KEY(vaga_id) REFERENCES vagas (id), 
	FOREIGN KEY(beneficio_id) REFERENCES beneficios (id)
);

CREATE TABLE vaga_requisito (
	vaga_id INTEGER NOT NULL, 
	requisito_id INTEGER NOT NULL, 
	PRIMARY KEY (vaga_id, requisito_id), 
	FOREIGN KEY(vaga_id) REFERENCES vagas (id), 
	FOREIGN KEY(requisito_id) REFERENCES requisitos (id)
);
