# CRM MULTICRED — versão inicial
Aplicação Flask + PostgreSQL, com interface responsiva. Sem comissões.

## Implantação
1. Crie um PostgreSQL gerenciado e um serviço web com Docker (por exemplo Render ou Railway).
2. Envie os arquivos deste diretório para um repositório privado e conecte-o ao serviço web.
3. Configure as variáveis DATABASE_URL (URL PostgreSQL), SECRET_KEY (valor aleatório longo), ADMIN_EMAIL e ADMIN_PASSWORD (senha forte exclusiva, pelo menos 12 caracteres). HTTPS=1 (padrão). Não publique segredos no repositório.
4. Faça o deploy usando o Dockerfile. O banco e a conta inicial são criados na inicialização. Use HTTPS. Entre com o administrador e crie os demais usuários.
5. Configure backups do banco e teste as permissões antes de cadastrar dados reais.

## Operação
Supervisor acompanha todos os vendedores de uma única equipe. Ranking somente no servidor para administrador. Vendedor vê sua carteira. Importação CSV UTF-8 com cabeçalhos nome,telefone,produto,origem. Duplicidade por telefone normalizado. WhatsApp abre conversa; não captura mensagens. Anúncios são lançados manualmente com referência. Agenda é consultada no painel.

## Limites e validação pendente
Versão inicial, não homologada. Sem deploy realizado, sem teste de integração com PostgreSQL. Sem recuperação de senha, MFA, limitação de tentativas de login, notificações externas, anexos, integração de redes sociais, auditoria completa, isolamento de várias equipes ou políticas RLS no banco (autorização implementada no servidor). Atendimentos contam registros, não clientes únicos. Fechamentos refletem carteira atual; transferências podem alterar atribuição histórica. Metas comerciais exibidas sem cálculo percentual. Importação aceita CSV, não XLSX. Duplicados são ignorados. Cadastros novos contam como lead e cadastro. Datas usam fuso do servidor/banco. Revisar LGPD, retenção, backups, logs, segurança e regras de indicadores antes de produção.
