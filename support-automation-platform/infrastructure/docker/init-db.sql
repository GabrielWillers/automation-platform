-- ============================================
-- Support Automation Platform
-- Database Initialization Script
-- ============================================

-- Cria extensões úteis
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- ============================================
-- Tabela: conversations
-- Histórico de todas as conversas de suporte
-- ============================================
CREATE TABLE IF NOT EXISTS conversations (
    id SERIAL PRIMARY KEY,
    thread_id VARCHAR(100) NOT NULL,
    message_id VARCHAR(100) UNIQUE NOT NULL,
    sender VARCHAR(255) NOT NULL,
    sender_name VARCHAR(255),
    subject VARCHAR(500) NOT NULL,
    question TEXT NOT NULL,
    response TEXT,
    response_html TEXT,
    score FLOAT,
    status VARCHAR(20) DEFAULT 'pending' NOT NULL,
    knowledge_sources JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP
);

-- Índices para performance
CREATE INDEX IF NOT EXISTS idx_conversations_thread_id ON conversations(thread_id);
CREATE INDEX IF NOT EXISTS idx_conversations_sender ON conversations(sender);
CREATE INDEX IF NOT EXISTS idx_conversations_status ON conversations(status);
CREATE INDEX IF NOT EXISTS idx_conversations_created_at ON conversations(created_at DESC);

-- Índice para busca full-text
CREATE INDEX IF NOT EXISTS idx_conversations_question_trgm
    ON conversations USING gin(question gin_trgm_ops);

-- ============================================
-- Tabela: processing_logs
-- Logs de processamento para auditoria
-- ============================================
CREATE TABLE IF NOT EXISTS processing_logs (
    id SERIAL PRIMARY KEY,
    conversation_id INTEGER REFERENCES conversations(id),
    step VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL,
    details JSONB DEFAULT '{}'::jsonb,
    duration_ms INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_processing_logs_conversation
    ON processing_logs(conversation_id);
CREATE INDEX IF NOT EXISTS idx_processing_logs_created_at
    ON processing_logs(created_at DESC);

-- ============================================
-- Tabela: knowledge_feedback
-- Feedback para melhoria contínua
-- ============================================
CREATE TABLE IF NOT EXISTS knowledge_feedback (
    id SERIAL PRIMARY KEY,
    conversation_id INTEGER REFERENCES conversations(id),
    rating INTEGER CHECK (rating >= 1 AND rating <= 5),
    feedback_text TEXT,
    was_helpful BOOLEAN,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_knowledge_feedback_conversation
    ON knowledge_feedback(conversation_id);

-- ============================================
-- View: conversation_summary
-- Vista resumida para dashboards
-- ============================================
CREATE OR REPLACE VIEW conversation_summary AS
SELECT
    DATE(created_at) as date,
    COUNT(*) as total_conversations,
    COUNT(*) FILTER (WHERE status = 'replied') as replied,
    COUNT(*) FILTER (WHERE status = 'needs_info') as needs_info,
    COUNT(*) FILTER (WHERE status = 'escalated') as escalated,
    ROUND(AVG(score)::numeric, 3) as avg_score
FROM conversations
GROUP BY DATE(created_at)
ORDER BY date DESC;

-- ============================================
-- Função: atualizar updated_at automaticamente
-- ============================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Trigger para conversations
DROP TRIGGER IF EXISTS update_conversations_updated_at ON conversations;
CREATE TRIGGER update_conversations_updated_at
    BEFORE UPDATE ON conversations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- Dados iniciais (opcional)
-- ============================================
-- INSERT INTO conversations (thread_id, message_id, sender, subject, question, status)
-- VALUES ('test-thread', 'test-message', 'test@example.com', 'Test Subject', 'Test question', 'pending');

-- Log de inicialização
DO $$
BEGIN
    RAISE NOTICE 'Database initialized successfully for Support Automation Platform';
END $$;
