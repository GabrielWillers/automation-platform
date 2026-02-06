"""
Script de Inicialização do Pinecone
====================================

Cria e configura o índice Pinecone necessário para o microserviço.
Execute este script UMA VEZ antes de usar o sistema pela primeira vez.
"""

import os
from pinecone import Pinecone, ServerlessSpec
from dotenv import load_dotenv

# Carregar variáveis de ambiente
load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
INDEX_NAME = os.getenv("PINECONE_INDEX", "support-kb")


def create_index():
    """Cria o índice Pinecone para a base de conhecimento"""
    
    if not PINECONE_API_KEY:
        print("❌ PINECONE_API_KEY não configurada!")
        print("   Configure a variável de ambiente antes de continuar.")
        return False
    
    try:
        print("\n" + "="*60)
        print("INICIALIZAÇÃO DO PINECONE")
        print("="*60)
        
        # Conectar ao Pinecone
        pc = Pinecone(api_key=PINECONE_API_KEY)
        
        # Verificar se índice já existe
        existing_indexes = [idx.name for idx in pc.list_indexes()]
        
        if INDEX_NAME in existing_indexes:
            print(f"\n⚠️  Índice '{INDEX_NAME}' já existe!")
            
            response = input("\nDeseja recriá-lo? Isso apagará TODOS os dados! (yes/no): ")
            if response.lower() != 'yes':
                print("\n✓ Operação cancelada. Usando índice existente.")
                return True
            
            print(f"\n🗑️  Deletando índice '{INDEX_NAME}'...")
            pc.delete_index(INDEX_NAME)
            print("✓ Índice deletado")
            
            # Aguardar alguns segundos
            import time
            print("⏳ Aguardando propagação...")
            time.sleep(5)
        
        # Criar novo índice
        print(f"\n📝 Criando índice '{INDEX_NAME}'...")
        
        pc.create_index(
            name=INDEX_NAME,
            dimension=1536,  # Dimensão do text-embedding-3-small
            metric="cosine",  # Métrica de similaridade
            spec=ServerlessSpec(
                cloud="aws",
                region="us-east-1"  # Ajuste conforme sua região preferida
            )
        )
        
        print("✓ Índice criado com sucesso!")
        
        # Verificar status
        print("\n📊 Informações do índice:")
        index_info = pc.describe_index(INDEX_NAME)
        print(f"   Nome: {index_info.name}")
        print(f"   Dimensão: {index_info.dimension}")
        print(f"   Métrica: {index_info.metric}")
        print(f"   Status: {index_info.status.state}")
        
        print("\n" + "="*60)
        print("INICIALIZAÇÃO CONCLUÍDA")
        print("="*60)
        print("\n✅ Pinecone configurado e pronto para uso!")
        print("\nPróximos passos:")
        print("1. Execute 'python example_usage.py' para testar")
        print("2. Execute 'python support_automation.py' para processar e-mails")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Erro ao criar índice: {e}")
        print("\nVerifique:")
        print("1. PINECONE_API_KEY está correta")
        print("2. Você tem permissão para criar índices")
        print("3. A região escolhida está disponível")
        return False


def show_index_info():
    """Mostra informações sobre o índice atual"""
    
    if not PINECONE_API_KEY:
        print("❌ PINECONE_API_KEY não configurada!")
        return
    
    try:
        pc = Pinecone(api_key=PINECONE_API_KEY)
        
        print("\n" + "="*60)
        print("INFORMAÇÕES DO ÍNDICE")
        print("="*60)
        
        existing_indexes = [idx.name for idx in pc.list_indexes()]
        
        if INDEX_NAME not in existing_indexes:
            print(f"\n❌ Índice '{INDEX_NAME}' não existe!")
            print("   Execute este script sem parâmetros para criar.")
            return
        
        index_info = pc.describe_index(INDEX_NAME)
        index = pc.Index(INDEX_NAME)
        stats = index.describe_index_stats()
        
        print(f"\nNome: {index_info.name}")
        print(f"Dimensão: {index_info.dimension}")
        print(f"Métrica: {index_info.metric}")
        print(f"Cloud: {index_info.spec.serverless.cloud}")
        print(f"Região: {index_info.spec.serverless.region}")
        print(f"Status: {index_info.status.state}")
        
        print(f"\nEstatísticas:")
        print(f"  Total de vetores: {stats.total_vector_count}")
        print(f"  Namespaces: {len(stats.namespaces)}")
        
        if stats.namespaces:
            for ns, info in stats.namespaces.items():
                ns_name = ns if ns else "(default)"
                print(f"    - {ns_name}: {info.vector_count} vetores")
        
    except Exception as e:
        print(f"\n❌ Erro: {e}")


def delete_index():
    """Deleta o índice (use com cuidado!)"""
    
    if not PINECONE_API_KEY:
        print("❌ PINECONE_API_KEY não configurada!")
        return
    
    try:
        pc = Pinecone(api_key=PINECONE_API_KEY)
        
        existing_indexes = [idx.name for idx in pc.list_indexes()]
        
        if INDEX_NAME not in existing_indexes:
            print(f"\n❌ Índice '{INDEX_NAME}' não existe!")
            return
        
        print("\n" + "="*60)
        print("⚠️  ATENÇÃO: OPERAÇÃO DESTRUTIVA")
        print("="*60)
        print(f"\nVocê está prestes a DELETAR o índice '{INDEX_NAME}'")
        print("TODOS os dados serão perdidos PERMANENTEMENTE!")
        
        confirm = input("\nDigite o nome do índice para confirmar: ")
        
        if confirm != INDEX_NAME:
            print("\n✓ Operação cancelada (nome não confere)")
            return
        
        print(f"\n🗑️  Deletando índice '{INDEX_NAME}'...")
        pc.delete_index(INDEX_NAME)
        print("✓ Índice deletado com sucesso")
        
    except Exception as e:
        print(f"\n❌ Erro: {e}")


def main():
    """Função principal"""
    import sys
    
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == "info":
            show_index_info()
        elif command == "delete":
            delete_index()
        else:
            print("Comando desconhecido!")
            print("\nUso:")
            print("  python setup_pinecone.py       # Criar índice")
            print("  python setup_pinecone.py info  # Ver informações")
            print("  python setup_pinecone.py delete  # Deletar índice")
    else:
        create_index()


if __name__ == "__main__":
    main()
