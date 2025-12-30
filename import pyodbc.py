import pyodbc
import os
import base64
from datetime import datetime, date
from email.message import EmailMessage
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# Configurações do Banco de Dados
DB_CONFIG = {
    'server': 'confidencial',
    'database': 'confidencial',
    'username': 'confidencial',
    'password': 'confidencial'
}

# Configurações do Gmail
SCOPES = ['https://www.googleapis.com/auth/gmail.send']
CREDENTIALS_FILE = r'C:\Users\gateway.bi\Documents\Scripts\Envio_Email_financeiro\client_secret_577313598652-gak0q8n0t4d7kt7l3svone3oj5qu0bfe.apps.googleusercontent.com.json'
TOKEN_FILE = r'C:\Users\gateway.bi\Documents\Scripts\Envio_Email_financeiro\token.json'
SENDER_EMAIL = 'confidencial'

# E-mails destinatários
RECIPIENT_EMAILS = ['confidencial', 'confidencial']

# Nome do script
SCRIPT_NAME = os.path.basename(__file__)

class EmailSender:
    def __init__(self):
        self.creds = None
        self.service = None

    def authenticate(self):
        """Autentica com a API do Gmail usando OAuth2"""
        print("🔐 Iniciando autenticação OAuth2...")
        
        if not os.path.exists(CREDENTIALS_FILE):
            raise FileNotFoundError(f"Arquivo de credenciais não encontrado: {CREDENTIALS_FILE}")
        
        print(f"✓ Arquivo de credenciais encontrado: {CREDENTIALS_FILE}")

        if os.path.exists(TOKEN_FILE):
            print("✓ Token anterior encontrado, carregando...")
            self.creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

        if not self.creds or not self.creds.valid:
            if self.creds and self.creds.expired and self.creds.refresh_token:
                print("🔄 Token expirado, tentando refresh...")
                try:
                    self.creds.refresh(Request())
                    print("✓ Token renovado com sucesso!")
                except Exception as e:
                    print(f"✗ Erro ao renovar token: {e}")
                    print("🔑 Iniciando novo fluxo de autenticação...")
                    self._run_oauth_flow()
            else:
                print("🔑 Iniciando novo fluxo de autenticação...")
                self._run_oauth_flow()

        self.service = build('gmail', 'v1', credentials=self.creds)
        print(" Autenticação Gmail concluída com sucesso!")

    def _run_oauth_flow(self):
        """Executa o fluxo OAuth com configuração específica para aplicativo web"""
        try:
            flow = InstalledAppFlow.from_client_secrets_file(
                CREDENTIALS_FILE, 
                SCOPES,
                redirect_uri='http://localhost:8080'
            )
            self.creds = flow.run_local_server(
                port=8080,
                success_message='✅ Autenticação concluída! Você pode fechar esta janela.',
                open_browser=True
            )
            
            with open(TOKEN_FILE, 'w') as token:
                token.write(self.creds.to_json())
            print("✓ Token salvo com sucesso!")
            
        except Exception as e:
            print(f"✗ Erro no fluxo OAuth: {e}")
            raise

    def send_email(self, to_emails, subject, body_text):
        """Envia um e-mail usando a API do Gmail"""
        try:
            msg = EmailMessage()
            msg['From'] = SENDER_EMAIL
            msg['To'] = ', '.join(to_emails)
            msg['Subject'] = subject
            msg.set_content(body_text)

            # Codifica a mensagem
            raw_message = base64.urlsafe_b64encode(msg.as_bytes()).decode()
            body = {'raw': raw_message}
            
            # Envia o e-mail
            print(f"📧 Enviando e-mail para: {', '.join(to_emails)}")
            
            self.service.users().messages().send(userId='me', body=body).execute()
            print(f"✅ E-mail enviado com sucesso!")
            return True
        except Exception as e:
            print(f" Erro ao enviar e-mail: {str(e)}")
            return False

class DatabaseManager:
    def __init__(self):
        self.conn = None

    def connect(self):
        """Conecta ao banco de dados SQL Server"""
        conn_str = (
            f"DRIVER={{ODBC Driver 17 for SQL Server}};"
            f"SERVER={DB_CONFIG['server']};"
            f"DATABASE={DB_CONFIG['database']};"
            f"UID={DB_CONFIG['username']};"
            f"PWD={DB_CONFIG['password']}"
        )
        try:
            self.conn = pyodbc.connect(conn_str)
            print("✅ Conexão com banco de dados estabelecida")
            return self.conn.cursor()
        except Exception as e:
            print(f" Erro ao conectar ao banco de dados: {str(e)}")
            return None

    def close(self):
        """Fecha a conexão com o banco de dados"""
        if self.conn:
            try:
                self.conn.close()
                print(" Conexão com banco de dados fechada")
            except Exception as e:
                print(f" Erro ao fechar conexão com o banco de dados: {str(e)}")

    def log_execution(self, status, error_message=None):
        """Registra a execução do script na tabela de log"""
        try:
            now = datetime.now()
            chave = f"{now.strftime('%Y%m%d%H%M%S')}-{SCRIPT_NAME}"
            data = now.date()
            hora = now.time()
            email = "marcus.costa@institutodds.org"
            
            temp_conn = None
            try:
                conn_str = (
                    f"DRIVER={{ODBC Driver 17 for SQL Server}};"
                    f"SERVER={DB_CONFIG['server']};"
                    f"DATABASE={DB_CONFIG['database']};"
                    f"UID={DB_CONFIG['username']};"
                    f"PWD={DB_CONFIG['password']}"
                )
                temp_conn = pyodbc.connect(conn_str)
                cursor = temp_conn.cursor()
                
                query = """
                INSERT INTO log_automacoes 
                (chave, nome_script, data, hora, status, email, mensagem_erro)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """
                cursor.execute(query, chave, SCRIPT_NAME, data, hora, status, email, error_message)
                temp_conn.commit()
                print(f"📝 Log registrado no banco de dados: {status}")
            finally:
                if temp_conn:
                    temp_conn.close()
        except Exception as e:
            print(f" Erro ao registrar log no banco de dados: {str(e)}")

    def execute_multas_juros_query(self):
        """Executa a query para buscar notas fiscais com multas e juros acima de 3000"""
        query = """
        select 
            Nufin,
            Numnota as NF, 
            isnull(vlrjuroinc,0)+isnull(VLRMULTAINC,0) as Valor_multas_e_juros,
            cc.Descrcencus as Centro_de_custo,
            par.nomeparc as Parceiro, 
            nat.descrnat as Natureza
        from VGFFINRAT  vg 
        inner join tsicus cc on cc.codcencus = vg.codcencus 
        inner join tgfnat nat on nat.codnat = vg.codnat
        inner join tgfpar par on par.codparc = vg.codparc
        where RECDESP = -1 
            and PROVISAO ='n'
            and DHBAIXA IS NULL 
            AND DTVENC < GETDATE()
            AND isnull(vlrjuroinc,0)+isnull(VLRMULTAINC,0) >= 3000
        """
        
        cursor = self.connect()
        if not cursor:
            return []
            
        try:
            print("🔍 Executando query para buscar notas com multas e juros...")
            cursor.execute(query)
            columns = [column[0] for column in cursor.description]
            rows = cursor.fetchall()
            
            result = []
            for row in rows:
                result.append(dict(zip(columns, row)))
            
            print(f" Query executada com sucesso. Encontrados {len(result)} registros.")
            return result
        except Exception as e:
          
            return []
        finally:
            if cursor:
                try:
                    cursor.close()
                except:
                    pass

def format_currency(value):
    """Formata valor como moeda brasileira"""
    try:
        # Converte para float se for string
        if isinstance(value, str):
            value = float(value.replace(',', '.'))
        return f"R$ {value:,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')
    except:
        return f"R$ {value}"

def generate_email_body(results):
    """Gera o corpo do e-mail com os resultados da query"""
    if not results:
        return None
    
    total_multas = 0
    try:
        total_multas = sum(float(item['Valor_multas_e_juros']) for item in results)
    except:
        # Se houver erro na soma, calcula de forma mais segura
        for item in results:
            try:
                val = item['Valor_multas_e_juros']
                if isinstance(val, str):
                    val = float(val.replace(',', '.'))
                total_multas += float(val)
            except:
                pass
    
    # Cria uma tabela simples sem tabulate
    table_lines = []
    table_lines.append("=" * 120)
    table_lines.append(f"{'Nufin':<10} {'NF':<15} {'Valor Multas/Juros':<25} {'Centro de Custo':<30} {'Parceiro':<25} {'Natureza':<20}")
    table_lines.append("=" * 120)
    
    for item in results:
        valor_formatado = format_currency(item['Valor_multas_e_juros'])
        # Trunca strings muito longas para melhor visualização
        centro_custo = str(item['Centro_de_custo'])[:27] + "..." if len(str(item['Centro_de_custo'])) > 30 else str(item['Centro_de_custo'])
        parceiro = str(item['Parceiro'])[:22] + "..." if len(str(item['Parceiro'])) > 25 else str(item['Parceiro'])
        natureza = str(item['Natureza'])[:17] + "..." if len(str(item['Natureza'])) > 20 else str(item['Natureza'])
        
        table_lines.append(f"{item['Nufin']:<10} {item['NF']:<15} {valor_formatado:<25} {centro_custo:<30} {parceiro:<25} {natureza:<20}")
    
    table_lines.append("=" * 120)
    table = "\n".join(table_lines)
    
    body = f"""Atenção , Prezados(a),

Essas Notas fiscais estão em aberto com multas e juros que já chegam a mais de R$ 3.000,00.

Se puderem, procurem saber porque o pagamento ainda não foi feito, para evitar um aumento ainda maior da multa.

**Total de registros encontrados: {len(results)}**
**Valor total em multas e juros: {format_currency(total_multas)}**

**Detalhes das Notas Fiscais:**
{table}

Obrigado!
"""
    
    return body

def main():
    hoje = date.today()
    print("=" * 60)
    print("AUTOMAÇÃO - NOTAS FISCAIS COM MULTA/JUROS > R$ 3.000,00")
    print(f"Iniciando processamento em {hoje.strftime('%d/%m/%Y')}")
    print("=" * 60)
    
    # Conecta ao banco de dados
    db_manager = DatabaseManager()
    
    try:
        # Executa a query
        print("\n📊 Executando consulta no banco de dados...")
        results = db_manager.execute_multas_juros_query()
        
        if not results:
            print("✅ Nenhuma nota fiscal encontrada com multas/juros acima de R$ 3.000,00.")
            print("⏭️ Nenhum e-mail será enviado.")
            db_manager.log_execution("Sucesso", "Nenhum registro encontrado - E-mail não enviado")
            return
        
        print(f" Encontradas {len(results)} notas fiscais com multas/juros acima de R$ 3.000,00.")
        
        # Gera o corpo do e-mail
        email_body = generate_email_body(results)
        
        if not email_body:
            error_msg = "Erro ao gerar corpo do e-mail"
            print(f" {error_msg}")
            db_manager.log_execution("Script mal sucedido", error_msg)
            return
        
        # Autentica no Gmail
        email_sender = EmailSender()
       
        try:
            email_sender.authenticate()
           
        except Exception as e:
            error_msg = f"Erro na autenticação com o Gmail: {str(e)}"
            print(f"{error_msg}")
            db_manager.log_execution("Script mal sucedido", error_msg)
            return
        
        # Define o assunto do e-mail
        subject = "*****Atenção existem notas ficais em aberto com multas e juros que já chegam a mais de 3000 reais *******"
        
        # Envia o e-mail
        print("\n📧 Preparando para enviar e-mail...")
        if email_sender.send_email(RECIPIENT_EMAILS, subject, email_body):
            success_msg = f"E-mail enviado com sucesso para {len(RECIPIENT_EMAILS)} destinatário(s) com {len(results)} registros."
            print(f" {success_msg}")
            db_manager.log_execution("Sucesso", success_msg)
        else:
            error_msg = "Falha ao enviar e-mail"
          
            db_manager.log_execution("Script mal sucedido", error_msg)
            
    except Exception as e:
        error_msg = f"Erro crítico: {str(e)}"
      
        try:
            db_manager.log_execution("Script mal sucedido", error_msg)
        except:
            print("Falha ao registrar o erro no banco de dados")
    finally:
        db_manager.close()
        print("\n Processo finalizado.")

if __name__ == "__main__":
    main()