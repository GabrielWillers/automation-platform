"""
Script de Exemplo e Testes
===========================

Demonstra o uso de cada componente do microserviço
e fornece testes básicos para validação.
"""

from support_automation import (
    TextCleaner,
    RegexExtractor,
    ExtractedFields,
    TextBuilder,
    EmbeddingGenerator,
    KnowledgeBase,
    ReplyGenerator,
    SupportAutomationPipeline,
    Config
)


def test_regex_extraction():
    """Testa a extração de campos via REGEX"""
    print("\n" + "="*60)
    print("TESTE 1: Extração via REGEX")
    print("="*60)
    
    email_body = """
    Olá equipe,
    
    Segue o registro:
    
    $problema$
    Usuário não consegue acessar a VPN após atualização do Windows 11.
    Aparece erro de certificado inválido.
    $/problema$
    
    $solucao$
    Reinstalar o cliente VPN versão 2.4.1 disponível no portal interno.
    Após instalação, reiniciar o computador.
    Verificar se o certificado digital está dentro da validade.
    $/solucao$
    
    $categoria$
    VPN
    $/categoria$
    
    $autor$
    João Silva - TI
    $/autor$
    
    Att,
    João
    """
    
    # Limpar texto
    cleaner = TextCleaner()
    clean_text = cleaner.clean(email_body)
    
    # Extrair campos
    extractor = RegexExtractor()
    fields = extractor.extract_all_fields(clean_text)
    
    print(f"\n✓ Problema encontrado: {bool(fields.problema)}")
    print(f"  Conteúdo: {fields.problema[:80]}..." if fields.problema else "  None")
    
    print(f"\n✓ Solução encontrada: {bool(fields.solucao)}")
    print(f"  Conteúdo: {fields.solucao[:80]}..." if fields.solucao else "  None")
    
    print(f"\n✓ Categoria: {fields.categoria}")
    print(f"✓ Autor: {fields.autor}")
    print(f"\n✓ Campos válidos: {fields.is_valid()}")
    
    return fields


def test_text_builder(fields: ExtractedFields):
    """Testa a construção do texto final"""
    print("\n" + "="*60)
    print("TESTE 2: Montagem do Texto Final")
    print("="*60)
    
    if not fields.is_valid():
        print("❌ Campos inválidos - pulando teste")
        return None
    
    builder = TextBuilder()
    final_text = builder.build_final_text(fields)
    
    print("\nTexto final formatado:")
    print("-" * 60)
    print(final_text)
    print("-" * 60)
    
    return final_text


def test_embedding(text: str):
    """Testa a geração de embeddings"""
    print("\n" + "="*60)
    print("TESTE 3: Geração de Embedding")
    print("="*60)
    
    if not text:
        print("❌ Texto vazio - pulando teste")
        return None
    
    try:
        generator = EmbeddingGenerator()
        embedding = generator.generate(text)
        
        print(f"\n✓ Embedding gerado com sucesso")
        print(f"  Dimensões: {len(embedding)}")
        print(f"  Primeiros 5 valores: {embedding[:5]}")
        print(f"  Tipo: {type(embedding[0])}")
        
        return embedding
        
    except Exception as e:
        print(f"❌ Erro ao gerar embedding: {e}")
        print("   Verifique se OPENAI_API_KEY está configurada")
        return None


def test_pinecone_query(embedding):
    """Testa consulta ao Pinecone"""
    print("\n" + "="*60)
    print("TESTE 4: Consulta ao Pinecone")
    print("="*60)
    
    if not embedding:
        print("❌ Embedding vazio - pulando teste")
        return None
    
    try:
        kb = KnowledgeBase()
        matches = kb.query(embedding)
        
        print(f"\n✓ Consulta realizada com sucesso")
        print(f"  Resultados encontrados: {len(matches)}")
        
        if matches:
            print("\n  Top 3 resultados:")
            for i, match in enumerate(matches[:3], 1):
                print(f"  {i}. Score: {match.score:.4f}")
                print(f"     ID: {match.id}")
                print(f"     Categoria: {match.metadata.get('categoria', 'N/A')}")
                print()
        
        should_index, best = kb.should_index(matches)
        print(f"✓ Deve indexar novo documento: {should_index}")
        
        if best:
            print(f"  Melhor match com score: {best.score:.4f}")
        
        return matches
        
    except Exception as e:
        print(f"❌ Erro ao consultar Pinecone: {e}")
        print("   Verifique se PINECONE_API_KEY e PINECONE_INDEX estão configurados")
        return None


def test_indexing(text: str, embedding, fields: ExtractedFields):
    """Testa a indexação de um documento"""
    print("\n" + "="*60)
    print("TESTE 5: Indexação no Pinecone")
    print("="*60)
    
    if not text or not embedding or not fields.is_valid():
        print("❌ Dados insuficientes - pulando teste")
        return
    
    try:
        kb = KnowledgeBase()
        
        # Verificar se deve indexar
        matches = kb.query(embedding)
        should_index, _ = kb.should_index(matches)
        
        if not should_index:
            print("⚠️  Documento similar já existe - NÃO indexando")
            print("   (isso é o comportamento correto de deduplicação)")
            return
        
        # Indexar
        doc_id = kb.index_document(text, embedding, fields)
        
        print(f"\n✓ Documento indexado com sucesso")
        print(f"  ID do documento: {doc_id}")
        print(f"  Categoria: {fields.categoria}")
        print(f"  Autor: {fields.autor}")
        
    except Exception as e:
        print(f"❌ Erro ao indexar: {e}")


def test_reply_generation(fields: ExtractedFields):
    """Testa a geração de resposta"""
    print("\n" + "="*60)
    print("TESTE 6: Geração de Resposta")
    print("="*60)
    
    if not fields or not fields.problema:
        print("❌ Problema não definido - pulando teste")
        return
    
    try:
        generator = ReplyGenerator()
        
        # Testar sem contexto
        print("\nGerando resposta SEM solução na base...")
        reply_no_context = generator.generate_reply(
            problema=fields.problema,
            match=None
        )
        
        print("\nResposta gerada:")
        print("-" * 60)
        print(reply_no_context)
        print("-" * 60)
        
    except Exception as e:
        print(f"❌ Erro ao gerar resposta: {e}")
        print("   Verifique se OPENAI_API_KEY está configurada")


def test_invalid_format():
    """Testa comportamento com formato inválido"""
    print("\n" + "="*60)
    print("TESTE 7: Formato Inválido (sem campos obrigatórios)")
    print("="*60)
    
    invalid_email = """
    Olá,
    
    Tive um problema com a impressora.
    Consegui resolver reiniciando.
    
    Abraços
    """
    
    cleaner = TextCleaner()
    extractor = RegexExtractor()
    
    clean = cleaner.clean(invalid_email)
    fields = extractor.extract_all_fields(clean)
    
    print(f"\n✓ Problema: {fields.problema}")
    print(f"✓ Solução: {fields.solucao}")
    print(f"✓ Válido: {fields.is_valid()}")
    
    if not fields.is_valid():
        print("\n✓ Validação funcionou corretamente!")
        print("  Sistema deve solicitar reenvio no formato correto")


def test_edge_cases():
    """Testa casos extremos"""
    print("\n" + "="*60)
    print("TESTE 8: Casos Extremos")
    print("="*60)
    
    extractor = RegexExtractor()
    
    # Teste 1: Tags case-insensitive
    text1 = "$PROBLEMA$ teste $/problema$"
    result1 = extractor.extract_field('problema', text1)
    print(f"\n✓ Case insensitive: {result1 is not None}")
    
    # Teste 2: Múltiplas linhas
    text2 = """
    $problema$
    Linha 1
    Linha 2
    Linha 3
    $/problema$
    """
    result2 = extractor.extract_field('problema', text2)
    print(f"✓ Múltiplas linhas: {bool(result2 and 'Linha 2' in result2)}")
    
    # Teste 3: Conteúdo vazio
    text3 = "$problema$  $/problema$"
    result3 = extractor.extract_field('problema', text3)
    print(f"✓ Conteúdo vazio: {result3 is None}")
    
    # Teste 4: Tags aninhadas (não deve funcionar)
    text4 = "$problema$ $solucao$ teste $/solucao$ $/problema$"
    result4 = extractor.extract_field('problema', text4)
    print(f"✓ Tags aninhadas tratadas: {result4 is not None}")


def run_all_tests():
    """Executa todos os testes em sequência"""
    print("\n" + "="*60)
    print("MICROSERVIÇO DE AUTOMAÇÃO DE SUPORTE")
    print("Suite de Testes e Exemplos")
    print("="*60)
    
    # Verificar configuração
    try:
        Config.validate()
        print("\n✓ Configuração validada com sucesso")
    except ValueError as e:
        print(f"\n❌ Erro de configuração: {e}")
        print("\n   Configure as variáveis de ambiente no arquivo .env")
        print("   Copie .env.example para .env e preencha os valores")
        return
    
    # Executar testes
    fields = test_regex_extraction()
    text = test_text_builder(fields)
    embedding = test_embedding(text)
    matches = test_pinecone_query(embedding)
    test_indexing(text, embedding, fields)
    test_reply_generation(fields)
    test_invalid_format()
    test_edge_cases()
    
    # Resumo
    print("\n" + "="*60)
    print("TESTES CONCLUÍDOS")
    print("="*60)
    print("\nPróximos passos:")
    print("1. Envie um e-mail de teste para a caixa configurada")
    print("2. Execute: python support_automation.py")
    print("3. Verifique os logs de processamento")
    print("4. Consulte o Pinecone para ver o documento indexado")


def example_production_usage():
    """Exemplo de uso em produção"""
    print("\n" + "="*60)
    print("EXEMPLO: Uso em Produção")
    print("="*60)
    
    code = """
# exemplo_producao.py

from support_automation import SupportAutomationPipeline
import time
import logging

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('support_automation.log'),
        logging.StreamHandler()
    ]
)

# Worker que roda continuamente
def worker_loop(interval_seconds=300):
    '''
    Worker que processa e-mails a cada X segundos
    
    Args:
        interval_seconds: intervalo entre execuções (padrão: 5 min)
    '''
    pipeline = SupportAutomationPipeline()
    
    while True:
        try:
            logging.info("Iniciando ciclo de processamento...")
            results = pipeline.run()
            
            # Métricas
            total = len(results)
            success = sum(1 for r in results if r['success'])
            indexed = sum(1 for r in results if r.get('indexed'))
            
            logging.info(f"Ciclo completo: {success}/{total} processados, {indexed} indexados")
            
        except KeyboardInterrupt:
            logging.info("Worker interrompido pelo usuário")
            break
        except Exception as e:
            logging.error(f"Erro no ciclo: {e}")
        
        # Aguardar próximo ciclo
        time.sleep(interval_seconds)

if __name__ == "__main__":
    worker_loop(interval_seconds=300)  # A cada 5 minutos
"""
    
    print(code)


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--example":
        example_production_usage()
    else:
        run_all_tests()
