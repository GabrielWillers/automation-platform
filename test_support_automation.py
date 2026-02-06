"""
Testes Unitários - Microserviço de Automação de Suporte
========================================================

Execute com: pytest test_support_automation.py -v
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from support_automation import (
    TextCleaner,
    RegexExtractor,
    ExtractedFields,
    TextBuilder,
    Config
)


# ========================
# FIXTURES
# ========================

@pytest.fixture
def valid_email_body():
    """Email com formato válido"""
    return """
    $problema$
    Sistema não autentica usuário após troca de senha
    $/problema$
    
    $solucao$
    Limpar cache do navegador e fazer logout/login
    $/solucao$
    
    $categoria$
    Sistema
    $/categoria$
    
    $autor$
    Ana Silva
    $/autor$
    """


@pytest.fixture
def minimal_email_body():
    """Email com apenas campos obrigatórios"""
    return """
    $problema$
    Impressora offline
    $/problema$
    
    $solucao$
    Reiniciar impressora e verificar cabo de rede
    $/solucao$
    """


@pytest.fixture
def invalid_email_body():
    """Email sem formato correto"""
    return "Tive um problema com o sistema. Consegui resolver reiniciando."


@pytest.fixture
def valid_fields():
    """ExtractedFields válido"""
    return ExtractedFields(
        problema="Sistema não responde",
        solucao="Reiniciar serviço",
        categoria="Sistema",
        autor="João"
    )


# ========================
# TESTES - TextCleaner
# ========================

class TestTextCleaner:
    """Testes para limpeza de texto"""
    
    def test_remove_html(self):
        """Deve remover tags HTML"""
        text = "<p>Teste com <strong>HTML</strong></p>"
        result = TextCleaner.clean(text)
        assert "<p>" not in result
        assert "<strong>" not in result
        assert "Teste com HTML" in result
    
    def test_normalize_line_breaks(self):
        """Deve normalizar quebras de linha"""
        text = "Linha1\r\nLinha2\rLinha3\nLinha4"
        result = TextCleaner.clean(text)
        assert "\r\n" not in result
        assert "\r" not in result
        lines = result.split("\n")
        assert len(lines) == 4
    
    def test_reduce_multiple_spaces(self):
        """Deve reduzir múltiplos espaços"""
        text = "Texto    com     espaços"
        result = TextCleaner.clean(text)
        assert "    " not in result
        assert "Texto com espaços" in result
    
    def test_strip_whitespace(self):
        """Deve remover espaços no início e fim"""
        text = "  \n  Texto  \n  "
        result = TextCleaner.clean(text)
        assert result == "Texto"
    
    def test_empty_string(self):
        """Deve lidar com string vazia"""
        result = TextCleaner.clean("")
        assert result == ""
    
    def test_none_value(self):
        """Deve lidar com None"""
        result = TextCleaner.clean(None)
        assert result == ""


# ========================
# TESTES - RegexExtractor
# ========================

class TestRegexExtractor:
    """Testes para extração via REGEX"""
    
    def test_extract_valid_field(self, valid_email_body):
        """Deve extrair campo válido"""
        result = RegexExtractor.extract_field('problema', valid_email_body)
        assert result is not None
        assert "Sistema não autentica" in result
    
    def test_extract_missing_field(self, valid_email_body):
        """Deve retornar None para campo inexistente"""
        result = RegexExtractor.extract_field('inexistente', valid_email_body)
        assert result is None
    
    def test_extract_case_insensitive(self):
        """Deve ser case-insensitive"""
        text = "$PROBLEMA$ teste $/problema$"
        result = RegexExtractor.extract_field('problema', text)
        assert result == "teste"
    
    def test_extract_multiline(self):
        """Deve extrair conteúdo com múltiplas linhas"""
        text = """
        $problema$
        Linha 1
        Linha 2
        Linha 3
        $/problema$
        """
        result = RegexExtractor.extract_field('problema', text)
        assert result is not None
        assert "Linha 1" in result
        assert "Linha 2" in result
        assert "Linha 3" in result
    
    def test_extract_empty_content(self):
        """Deve retornar None para conteúdo vazio"""
        text = "$problema$   $/problema$"
        result = RegexExtractor.extract_field('problema', text)
        assert result is None
    
    def test_extract_all_fields_valid(self, valid_email_body):
        """Deve extrair todos os campos de um email válido"""
        fields = RegexExtractor.extract_all_fields(valid_email_body)
        assert fields.problema is not None
        assert fields.solucao is not None
        assert fields.categoria == "Sistema"
        assert fields.autor == "Ana Silva"
    
    def test_extract_all_fields_minimal(self, minimal_email_body):
        """Deve extrair apenas campos obrigatórios"""
        fields = RegexExtractor.extract_all_fields(minimal_email_body)
        assert fields.problema is not None
        assert fields.solucao is not None
        assert fields.categoria is None
        assert fields.autor is None
    
    def test_extract_all_fields_invalid(self, invalid_email_body):
        """Deve retornar campos None para email inválido"""
        fields = RegexExtractor.extract_all_fields(invalid_email_body)
        assert fields.problema is None
        assert fields.solucao is None


# ========================
# TESTES - ExtractedFields
# ========================

class TestExtractedFields:
    """Testes para validação de campos"""
    
    def test_is_valid_with_required_fields(self):
        """Deve ser válido com campos obrigatórios"""
        fields = ExtractedFields(
            problema="Teste",
            solucao="Teste",
            categoria=None,
            autor=None
        )
        assert fields.is_valid() is True
    
    def test_is_invalid_without_problema(self):
        """Deve ser inválido sem problema"""
        fields = ExtractedFields(
            problema=None,
            solucao="Teste",
            categoria=None,
            autor=None
        )
        assert fields.is_valid() is False
    
    def test_is_invalid_without_solucao(self):
        """Deve ser inválido sem solução"""
        fields = ExtractedFields(
            problema="Teste",
            solucao=None,
            categoria=None,
            autor=None
        )
        assert fields.is_valid() is False
    
    def test_is_invalid_empty_strings(self):
        """Deve ser inválido com strings vazias"""
        fields = ExtractedFields(
            problema="",
            solucao="",
            categoria=None,
            autor=None
        )
        assert fields.is_valid() is False


# ========================
# TESTES - TextBuilder
# ========================

class TestTextBuilder:
    """Testes para construção de texto final"""
    
    def test_build_valid_text(self, valid_fields):
        """Deve construir texto no formato correto"""
        result = TextBuilder.build_final_text(valid_fields)
        assert "Problema:" in result
        assert "Solução:" in result
        assert valid_fields.problema in result
        assert valid_fields.solucao in result
    
    def test_build_raises_on_invalid_fields(self):
        """Deve lançar ValueError com campos inválidos"""
        fields = ExtractedFields(
            problema=None,
            solucao="Teste",
            categoria=None,
            autor=None
        )
        with pytest.raises(ValueError, match="Campos obrigatórios"):
            TextBuilder.build_final_text(fields)
    
    def test_build_format_structure(self, valid_fields):
        """Deve ter estrutura exata do formato"""
        result = TextBuilder.build_final_text(valid_fields)
        lines = result.split('\n')
        assert lines[0] == "Problema:"
        assert lines[2] == "Solução:"


# ========================
# TESTES - INTEGRAÇÃO
# ========================

class TestIntegration:
    """Testes de integração do pipeline"""
    
    def test_full_extraction_pipeline(self, valid_email_body):
        """Deve processar email completo"""
        # Limpar
        cleaner = TextCleaner()
        clean_text = cleaner.clean(valid_email_body)
        
        # Extrair
        extractor = RegexExtractor()
        fields = extractor.extract_all_fields(clean_text)
        
        # Validar
        assert fields.is_valid()
        
        # Construir
        builder = TextBuilder()
        final_text = builder.build_final_text(fields)
        
        assert "Problema:" in final_text
        assert "Sistema não autentica" in final_text
    
    def test_minimal_pipeline(self, minimal_email_body):
        """Deve processar email mínimo"""
        cleaner = TextCleaner()
        extractor = RegexExtractor()
        builder = TextBuilder()
        
        clean = cleaner.clean(minimal_email_body)
        fields = extractor.extract_all_fields(clean)
        
        assert fields.is_valid()
        assert fields.categoria is None  # Opcional
        
        final = builder.build_final_text(fields)
        assert "Impressora offline" in final
    
    def test_invalid_pipeline_should_fail(self, invalid_email_body):
        """Deve falhar com email inválido"""
        cleaner = TextCleaner()
        extractor = RegexExtractor()
        
        clean = cleaner.clean(invalid_email_body)
        fields = extractor.extract_all_fields(clean)
        
        assert not fields.is_valid()


# ========================
# TESTES - EDGE CASES
# ========================

class TestEdgeCases:
    """Testes de casos extremos"""
    
    def test_nested_tags(self):
        """Deve lidar com tags aninhadas"""
        text = "$problema$ $solucao$ nested $/solucao$ $/problema$"
        result = RegexExtractor.extract_field('problema', text)
        # Deve extrair o conteúdo até o primeiro fechamento
        assert result is not None
    
    def test_special_characters(self):
        """Deve preservar caracteres especiais"""
        text = "$problema$ @#$%^&*() $/problema$"
        result = RegexExtractor.extract_field('problema', text)
        assert "@#$%^&*()" in result
    
    def test_unicode_characters(self):
        """Deve lidar com caracteres Unicode"""
        text = "$problema$ Ação, café, não $/problema$"
        result = RegexExtractor.extract_field('problema', text)
        assert "ção" in result
        assert "café" in result
        assert "não" in result
    
    def test_very_long_content(self):
        """Deve processar conteúdo muito longo"""
        long_text = "A" * 10000
        text = f"$problema$ {long_text} $/problema$"
        result = RegexExtractor.extract_field('problema', text)
        assert len(result) == 10000
    
    def test_multiple_same_tags(self):
        """Deve extrair primeira ocorrência com tags duplicadas"""
        text = "$problema$ primeiro $/problema$ $problema$ segundo $/problema$"
        result = RegexExtractor.extract_field('problema', text)
        assert "primeiro" in result
        # REGEX pega a primeira correspondência


# ========================
# TESTES - MOCKING
# ========================

class TestWithMocks:
    """Testes usando mocks para componentes externos"""
    
    @patch('support_automation.OpenAI')
    def test_embedding_generation_mock(self, mock_openai):
        """Deve gerar embedding (mockado)"""
        from support_automation import EmbeddingGenerator
        
        # Mock da resposta
        mock_response = Mock()
        mock_response.data = [Mock(embedding=[0.1] * 1536)]
        mock_openai.return_value.embeddings.create.return_value = mock_response
        
        generator = EmbeddingGenerator()
        embedding = generator.generate("texto de teste")
        
        assert len(embedding) == 1536
        assert all(v == 0.1 for v in embedding)
    
    @patch('support_automation.Pinecone')
    def test_pinecone_query_mock(self, mock_pinecone):
        """Deve consultar Pinecone (mockado)"""
        from support_automation import KnowledgeBase
        
        # Mock da resposta
        mock_index = Mock()
        mock_index.query.return_value = {
            'matches': [
                {
                    'id': 'doc1',
                    'score': 0.85,
                    'metadata': {'categoria': 'VPN'}
                }
            ]
        }
        mock_pinecone.return_value.Index.return_value = mock_index
        
        kb = KnowledgeBase()
        matches = kb.query([0.1] * 1536)
        
        assert len(matches) == 1
        assert matches[0].score == 0.85


# ========================
# CONFIGURAÇÃO PYTEST
# ========================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
