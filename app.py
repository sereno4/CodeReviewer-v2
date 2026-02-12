"""
CodeReviewer v2.1 - Sistema Completo de Análise de Código
✅ PDF 100% funcional em CPU • Blocos organizados • Score de qualidade
"""

import os
import warnings
warnings.filterwarnings('ignore')

os.environ['TOKENIZERS_PARALLELISM'] = 'false'

import gradio as gr
from pygments import highlight
from pygments.lexers import PythonLexer, JavascriptLexer
from pygments.formatters import HtmlFormatter
from fpdf import FPDF
import re
import io
from datetime import datetime

class CodeReviewer:
    """Analisa código-fonte com score completo e sugestões"""
    
    def __init__(self):
        # Regras com pesos para cálculo de score
        self.rules = {
            'security': {
                'python': [
                    {'pattern': 'eval(', 'weight': -25, 'issue': 'eval() encontrado - execução de código não confiável', 'severity': 'critical'},
                    {'pattern': 'exec(', 'weight': -25, 'issue': 'exec() encontrado - execução de código não confiável', 'severity': 'critical'},
                    {'pattern': 'input(', 'weight': -15, 'issue': 'input() sem tratamento de exceção', 'severity': 'high'},
                    {'pattern': 'pickle.loads(', 'weight': -20, 'issue': 'pickle.loads() - risco de desserialização insegura', 'severity': 'high'},
                    {'pattern': 'os.system(', 'weight': -18, 'issue': 'os.system() - comando shell sem sanitização', 'severity': 'high'},
                    {'pattern': 'subprocess.call(', 'weight': -12, 'issue': 'subprocess.call() sem shell=False', 'severity': 'medium'},
                    {'pattern': 'pickle.load(', 'weight': -20, 'issue': 'pickle.load() - risco de desserialização insegura', 'severity': 'high'}
                ],
                'javascript': [
                    {'pattern': 'eval(', 'weight': -25, 'issue': 'eval() encontrado - risco de XSS', 'severity': 'critical'},
                    {'pattern': 'innerHTML', 'weight': -20, 'issue': 'innerHTML sem sanitização - risco de XSS', 'severity': 'high'},
                    {'pattern': 'document.write(', 'weight': -20, 'issue': 'document.write() - risco de XSS', 'severity': 'high'},
                    {'pattern': 'localStorage', 'weight': -10, 'issue': 'localStorage sem criptografia - dados sensíveis expostos', 'severity': 'medium'},
                    {'pattern': 'XMLHttpRequest', 'weight': -15, 'issue': 'XMLHttpRequest sem validação - risco de SSRF', 'severity': 'medium'},
                    {'pattern': 'fetch(', 'weight': -15, 'issue': 'fetch() sem validação de URL - risco de SSRF', 'severity': 'medium'}
                ]
            },
            'best_practice': {
                'python': [
                    {'pattern': '== None', 'weight': -8, 'issue': 'Use "is None" em vez de "== None"', 'severity': 'medium'},
                    {'pattern': '== True', 'weight': -8, 'issue': 'Evite comparações explícitas com True/False', 'severity': 'medium'},
                    {'pattern': 'import *', 'weight': -10, 'issue': 'Evite "import *" - polui namespace', 'severity': 'medium'},
                    {'pattern': 'global ', 'weight': -12, 'issue': 'Evite variáveis globais - quebra encapsulamento', 'severity': 'medium'}
                ],
                'javascript': [
                    {'pattern': 'var ', 'weight': -8, 'issue': 'Use const/let em vez de var', 'severity': 'medium'},
                    {'pattern': '==', 'weight': -6, 'issue': 'Use === em vez de == para comparações estritas', 'severity': 'medium'},
                    {'pattern': 'alert(', 'weight': -5, 'issue': 'alert() não é apropriado para aplicações reais', 'severity': 'low'},
                    {'pattern': 'with(', 'weight': -15, 'issue': 'Evite "with()" - comportamento imprevisível', 'severity': 'high'}
                ]
            },
            'performance': {
                'python': [
                    {'pattern': 'for i in range(len(', 'weight': -8, 'issue': 'Use "for item in list" em vez de range(len())', 'severity': 'medium'},
                    {'pattern': '+=', 'weight': -10, 'issue': 'Concatenação de strings com += em loops - use join()', 'severity': 'medium'},
                    {'pattern': 'time.sleep(', 'weight': -6, 'issue': 'time.sleep() bloqueante - considere async/await', 'severity': 'low'}
                ],
                'javascript': [
                    {'pattern': 'for (var i = 0; i <', 'weight': -8, 'issue': 'Use for...of ou forEach() para arrays', 'severity': 'medium'},
                    {'pattern': '$(selector).each(', 'weight': -5, 'issue': 'jQuery .each() pode ser lento - considere vanilla JS', 'severity': 'low'},
                    {'pattern': 'setInterval(', 'weight': -10, 'issue': 'setInterval() sem limpeza - risco de memory leak', 'severity': 'medium'}
                ]
            }
        }
        
        # Sugestões de melhoria por categoria
        self.suggestions = {
            'security': [
                "✅ Implemente validação de entrada rigorosa",
                "✅ Use bibliotecas seguras em vez de eval/exec",
                "✅ Sanitize todas as entradas do usuário",
                "✅ Implemente Content Security Policy (CSP)",
                "✅ Use HTTPS para todas as requisições"
            ],
            'best_practice': [
                "✅ Siga PEP 8 (Python) ou Airbnb Style Guide (JS)",
                "✅ Escreva testes unitários para funções críticas",
                "✅ Use type hints (Python) ou TypeScript (JS)",
                "✅ Documente funções complexas com docstrings",
                "✅ Evite código duplicado - extraia funções"
            ],
            'performance': [
                "✅ Otimize loops aninhados",
                "✅ Use caching para operações repetidas",
                "✅ Minimize chamadas assíncronas desnecessárias",
                "✅ Use lazy loading para recursos pesados",
                "✅ Profile seu código para identificar gargalos"
            ]
        }
    
    def analyze_code(self, code, language):
        """Analisa código e retorna score completo com sugestões"""
        if not code or len(code.strip()) < 10:
            return {"error": "Código muito curto. Envie pelo menos 10 caracteres."}
        
        # Inicializar resultados
        results = {
            'security': {'issues': [], 'score': 100, 'weight': 0.4},
            'best_practice': {'issues': [], 'score': 100, 'weight': 0.35},
            'performance': {'issues': [], 'score': 100, 'weight': 0.25}
        }
        
        code_lines = code.split('\n')
        
        # Analisar cada categoria
        for category in ['security', 'best_practice', 'performance']:
            if language in self.rules[category]:
                for rule in self.rules[category][language]:
                    pattern_found = False
                    for line_num, line in enumerate(code_lines, 1):
                        if rule['pattern'].lower() in line.lower():
                            if not any(issue['pattern'] == rule['pattern'] for issue in results[category]['issues']):
                                results[category]['issues'].append({
                                    'type': category,
                                    'issue': rule['issue'],
                                    'severity': rule['severity'],
                                    'line_number': line_num,
                                    'line_content': line.strip()[:80] + ('...' if len(line) > 80 else ''),
                                    'pattern': rule['pattern'],
                                    'weight_loss': rule['weight']
                                })
                                pattern_found = True
                                break
                    
                    # Aplicar perda de score
                    if pattern_found:
                        results[category]['score'] += rule['weight']
                        results[category]['score'] = max(0, results[category]['score'])
        
        # Calcular score final ponderado
        weighted_scores = []
        for category in results:
            weighted_scores.append(results[category]['score'] * results[category]['weight'])
        
        final_score = min(100, max(0, sum(weighted_scores)))
        
        # Classificar complexidade e risco
        complexity = self._classify_complexity(code)
        risk_level = self._classify_risk(final_score)
        
        return {
            'results': results,
            'final_score': round(final_score),
            'complexity': complexity,
            'risk_level': risk_level,
            'total_issues': sum(len(results[cat]['issues']) for cat in results),
            'language': language,
            'suggestions': self._get_suggestions(results)
        }
    
    def _classify_complexity(self, code):
        """Classifica complexidade do código"""
        lines = len(code.split('\n'))
        functions = len(re.findall(r'def\s+\w+|function\s+\w+|const\s+\w+\s*=\s*\(', code))
        conditionals = len(re.findall(r'if\s+|else\s+|switch\s+|for\s+|while\s+', code))
        
        complexity_score = lines * 0.3 + functions * 0.4 + conditionals * 0.3
        
        if complexity_score < 15:
            return "BAIXA"
        elif complexity_score < 30:
            return "MODERADA"
        else:
            return "ALTA"
    
    def _classify_risk(self, score):
        """Classifica nível de risco baseado no score"""
        if score >= 85:
            return "BAIXO"
        elif score >= 70:
            return "MÉDIO"
        elif score >= 50:
            return "ALTO"
        else:
            return "CRÍTICO"
    
    def _get_suggestions(self, results):
        """Gera sugestões baseadas nos problemas encontrados"""
        suggestions = []
        
        # Adicionar sugestões gerais
        suggestions.extend(self.suggestions['security'][:2])
        suggestions.extend(self.suggestions['best_practice'][:2])
        suggestions.extend(self.suggestions['performance'][:2])
        
        # Adicionar sugestões específicas
        if results['security']['issues']:
            suggestions.append("🔒 Priorize correção de problemas de segurança críticos primeiro")
        if results['best_practice']['issues']:
            suggestions.append("📚 Refatore o código seguindo boas práticas da linguagem")
        if results['performance']['issues']:
            suggestions.append("⚡ Otimize as áreas de performance identificadas")
        
        return suggestions[:5]

def highlight_code(code, language):
    """Realça sintaxe do código para exibição"""
    try:
        if language == 'python':
            lexer = PythonLexer()
        else:
            lexer = JavascriptLexer()
        
        formatter = HtmlFormatter(style='colorful', linenos=True, cssclass="codehilite")
        return highlight(code, lexer, formatter)
    except:
        lines = code.split('\n')
        highlighted = '<div class="fallback-code" style="background:#f6f8fa; padding:15px; border-radius:8px; font-family:monospace; white-space:pre;">'
        for i, line in enumerate(lines, 1):
            highlighted += f'<span style="color:#6e7681;">{i:3}</span> {line}<br>'
        highlighted += '</div>'
        return highlighted

def generate_pdf_report(analysis, code, language):
    """Gera relatório PDF com análise completa - CORRIGIDO PARA HF SPACES"""
    try:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)
        
        # Cabeçalho
        pdf.set_font("Arial", 'B', 18)
        pdf.set_text_color(40, 40, 120)
        pdf.cell(0, 15, "CodeReviewer - Relatório de Análise de Código", ln=True, align='C')
        pdf.ln(5)
        
        pdf.set_font("Arial", '', 11)
        pdf.set_text_color(80, 80, 80)
        pdf.cell(0, 6, f"Linguagem: {language.upper()} | Data: {datetime.now().strftime('%d/%m/%Y %H:%M')}", ln=True, align='C')
        pdf.ln(10)
        
        # Score geral
        pdf.set_font("Arial", 'B', 14)
        pdf.set_text_color(0, 0, 0)
        pdf.cell(0, 10, "📊 SCORE GERAL", ln=True)
        pdf.ln(3)
        
        pdf.set_font("Arial", '', 12)
        pdf.cell(0, 8, f"Score Final: {analysis['final_score']}/100", ln=True)
        pdf.cell(0, 8, f"Nível de Risco: {analysis['risk_level']}", ln=True)
        pdf.cell(0, 8, f"Complexidade: {analysis['complexity']}", ln=True)
        pdf.cell(0, 8, f"Total de Problemas: {analysis['total_issues']}", ln=True)
        pdf.ln(10)
        
        # Resultados por categoria
        categories = {
            'security': ('Segurança', 220, 20, 60),
            'best_practice': ('Boas Práticas', 60, 180, 60),
            'performance': ('Performance', 255, 150, 0)
        }
        
        for category, (name, r, g, b) in categories.items():
            pdf.set_font("Arial", 'B', 13)
            pdf.set_text_color(r, g, b)
            pdf.cell(0, 10, f"🔍 {name} ({analysis['results'][category]['score']}/100)", ln=True)
            pdf.ln(3)
            
            pdf.set_font("Arial", '', 10)
            pdf.set_text_color(0, 0, 0)
            issues = analysis['results'][category]['issues']
            if issues:
                for issue in issues[:5]:
                    severity_symbol = "🔴" if issue['severity'] == 'critical' else "🟠" if issue['severity'] == 'high' else "🟡" if issue['severity'] == 'medium' else "🟢"
                    # Tratar encoding para PDF
                    issue_text = f"{severity_symbol} Linha {issue['line_number']}: {issue['issue'][:80]}"
                    try:
                        pdf.cell(0, 6, issue_text, ln=True)
                    except:
                        pdf.cell(0, 6, f"{severity_symbol} Linha {issue['line_number']}: Problema detectado", ln=True)
            else:
                pdf.cell(0, 6, "✅ Nenhum problema detectado nesta categoria", ln=True)
            pdf.ln(5)
        
        # Sugestões de melhoria
        pdf.add_page()
        pdf.set_font("Arial", 'B', 14)
        pdf.set_text_color(40, 120, 40)
        pdf.cell(0, 10, "💡 SUGESTÕES DE MELHORIA", ln=True)
        pdf.ln(5)
        
        pdf.set_font("Arial", '', 11)
        pdf.set_text_color(0, 0, 0)
        for i, suggestion in enumerate(analysis['suggestions'], 1):
            try:
                pdf.cell(0, 7, f"{i}. {suggestion}", ln=True)
            except:
                pdf.cell(0, 7, f"{i}. Sugestão de melhoria", ln=True)
        
        # Rodapé
        pdf.set_y(-30)
        pdf.set_fill_color(245, 247, 250)
        pdf.rect(0, pdf.get_y(), 210, 30, 'F')
        pdf.set_font("Arial", 'B', 10)
        pdf.set_text_color(40, 120, 180)
        pdf.cell(0, 6, "CodeReviewer v2.1 - Análise de Código com IA", ln=True, align='C')
        pdf.set_font("Arial", '', 9)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(0, 5, "⚠️ Este relatório é gerado automaticamente. Sempre revise manualmente o código.", ln=True, align='C')
        
        # Retornar bytes do PDF
        pdf_bytes = pdf.output(dest='S').encode('latin-1')
        return pdf_bytes
        
    except Exception as e:
        print(f"Erro ao gerar PDF: {e}")
        return None

def review_code(code_input, language):
    """Função principal para interface Gradio - CORRIGIDA"""
    if not code_input or len(code_input.strip()) < 10:
        return (
            "<div style='color:#d32f2f; padding:20px; text-align:center; background:#ffebee; border-radius:12px; font-size:16px; font-weight:bold;'>⚠️ Envie um código com pelo menos 10 caracteres</div>",
            highlight_code("// Aguardando código para análise...", "javascript"),
            None
        )
    
    try:
        reviewer = CodeReviewer()
        analysis = reviewer.analyze_code(code_input, language)
        
        if 'error' in analysis:
            return (
                f"<div style='color:#c62828; padding:20px; background:#ffebee; border-radius:12px; font-size:15px; font-weight:bold; text-align:center;'>❌ {analysis['error']}</div>",
                highlight_code(code_input, language),
                None
            )
        
        # Gerar PDF em bytes
        pdf_bytes = generate_pdf_report(analysis, code_input, language)
        
        # Criar HTML com blocos organizados
        resultado_html = create_organized_result(analysis, code_input, language)
        highlighted_code = highlight_code(code_input, language)
        
        # Se PDF foi gerado com sucesso, retornar como BytesIO
        if pdf_bytes is not None:
            pdf_file = io.BytesIO(pdf_bytes)
            return resultado_html, highlighted_code, pdf_file
        else:
            return resultado_html, highlighted_code, None
        
    except Exception as e:
        erro_html = f"""
        <div style='color:#c62828; padding:25px; background:#ffebee; border-radius:16px; font-size:16px; line-height:1.6; text-align:center;'>
            <div style='font-weight:bold; margin-bottom:15px; font-size:20px;'>❌ Erro durante análise</div>
            <div style='font-family:monospace; background:#ffcdd2; padding:15px; border-radius:10px; margin-top:10px;'>
                {str(e)[:200]}
            </div>
        </div>
        """
        return erro_html, highlight_code(code_input, language), None

def create_organized_result(analysis, code, language):
    """Cria HTML com blocos organizados por categoria"""
    final_score = analysis['final_score']
    risk_level = analysis['risk_level']
    complexity = analysis['complexity']
    
    # Cores por nível de risco
    risk_colors = {
        'BAIXO': '#2E7D32',
        'MÉDIO': '#F57C00', 
        'ALTO': '#D32F2F',
        'CRÍTICO': '#B71C1C'
    }
    
    risk_emojis = {
        'BAIXO': '✅',
        'MÉDIO': '⚠️',
        'ALTO': '❌',
        'CRÍTICO': '❌❌'
    }
    
    resultado_html = f"""
    <div style='max-width:850px; margin:0 auto; font-family:Segoe UI, system-ui;'>
        <!-- SCORE GERAL -->
        <div style='text-align:center; background:{risk_colors[risk_level]}08; border-radius:20px; padding:25px; margin-bottom:25px; border:2px solid {risk_colors[risk_level]}25;'>
            <div style='font-size:60px; margin-bottom:15px;'>{risk_emojis[risk_level]}</div>
            <h2 style='color:{risk_colors[risk_level]}; font-size:32px; margin:0 0 15px 0; font-weight:800;'>Score: {final_score}/100</h2>
            <div style='font-size:24px; font-weight:700; color:{risk_colors[risk_level]}; margin-bottom:15px;'>
                Risco: {risk_level} • Complexidade: {complexity}
            </div>
            <div style='width:100%; max-width:360px; height:22px; background:rgba(0,0,0,0.08); border-radius:11px; margin:0 auto 18px; overflow:hidden;'>
                <div style='width:{final_score}%; height:100%; background:{risk_colors[risk_level]}; border-radius:11px;'></div>
            </div>
            <div style='margin-top:10px; color:#546e7a; font-size:14px;'>
                Total de problemas: {analysis['total_issues']} • Linguagem: {language.upper()}
            </div>
        </div>
    """
    
    # Categorias com cores específicas
    categories = {
        'security': {'name': '🔒 Segurança', 'color': '#C62828', 'bg': '#ffcdd2'},
        'best_practice': {'name': '📚 Boas Práticas', 'color': '#F57C00', 'bg': '#ffe0b2'},
        'performance': {'name': '⚡ Performance', 'color': '#1976D2', 'bg': '#bbdefb'}
    }
    
    for category, info in categories.items():
        issues = analysis['results'][category]['issues']
        category_score = analysis['results'][category]['score']
        
        resultado_html += f"""
        <div style='background:{info['bg']}; border-radius:16px; padding:20px; margin-bottom:20px; border-left:5px solid {info['color']};'>
            <div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:15px;'>
                <h3 style='color:{info['color']}; margin:0; font-size:22px; font-weight:700;'>{info['name']}</h3>
                <div style='background:white; padding:4px 12px; border-radius:20px; font-weight:700; color:{info['color']};'>
                    {category_score}/100
                </div>
            </div>
        """
        
        if issues:
            for issue in issues[:6]:
                severity_colors = {
                    'critical': '#b71c1c',
                    'high': '#d32f2f', 
                    'medium': '#f57c00',
                    'low': '#2e7d32'
                }
                
                severity_emojis = {
                    'critical': '🔴',
                    'high': '🔴',
                    'medium': '🟠', 
                    'low': '🟢'
                }
                
                resultado_html += f"""
                <div style='background:white; border-radius:12px; padding:15px; margin:10px 0; border-left:3px solid {severity_colors[issue['severity']]};'>
                    <div style='display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:10px;'>
                        <div style='font-weight:600; color:{severity_colors[issue['severity']]}; font-size:15px; display:flex; align-items:center; gap:8px;'>
                            {severity_emojis[issue['severity']]} {issue['issue']}
                        </div>
                        <div style='background:{severity_colors[issue['severity']]}; color:white; padding:2px 8px; border-radius:12px; font-size:12px; font-weight:bold;'>
                            Linha {issue['line_number']}
                        </div>
                    </div>
                    <div style='font-family:monospace; background:#f5f5f5; padding:10px; border-radius:8px; margin:8px 0; font-size:13px;'>
                        {issue['line_content']}
                    </div>
                </div>
                """
        else:
            resultado_html += """
            <div style='text-align:center; padding:20px; color:#37474f;'>
                ✅ Nenhum problema detectado nesta categoria
            </div>
            """
        
        resultado_html += "</div>"
    
    # SUGESTÕES DE MELHORIA
    resultado_html += """
    <div style='background:#e8f5e9; border-radius:16px; padding:20px; margin-top:25px; border-left:5px solid #2e7d32;'>
        <h3 style='color:#1b5e20; margin:0 0 15px 0; font-size:22px; font-weight:700;'>💡 Sugestões de Melhoria</h3>
    """
    
    for i, suggestion in enumerate(analysis['suggestions'][:5], 1):
        resultado_html += f"""
        <div style='display:flex; align-items:flex-start; gap:12px; margin:12px 0;'>
            <div style='background:#c8e6c9; color:#1b5e20; width:24px; height:24px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-weight:700; font-size:14px;'>
                {i}
            </div>
            <div style='color:#2e7d32; font-size:15px; line-height:1.5;'>
                {suggestion}
            </div>
        </div>
        """
    
    resultado_html += """
        </div>
    </div>
    """
    
    return resultado_html

# ============================================
# INTERFACE GRADIO
# ============================================

with gr.Blocks(theme=gr.themes.Soft(), title="CodeReviewer - Análise Completa de Código") as demo:
    gr.Markdown("""
    <div style='text-align:center; max-width:800px; margin:0 auto 30px auto; padding:0 15px;'>
        <div style='background:linear-gradient(135deg, #e8f5e9, #c8e6c9); border-radius:24px; padding:30px; box-shadow:0 6px 20px rgba(46,125,50,0.15);'>
            <h1 style='font-size:42px; font-weight:800; margin:0 0 15px 0; color:#1b5e20; line-height:1.15;'>💻 CodeReviewer v2.1</h1>
            <p style='font-size:19px; color:#2e7d32; line-height:1.6; max-width:650px; margin:0 auto; font-weight:400;'>
                Análise completa de código com score, categorias organizadas e sugestões de melhoria
            </p>
            <div style='background:#c8e6c9; border-radius:14px; padding:15px; margin-top:20px; display:inline-block;'>
                <p style='margin:0; color:#1b5e20; font-size:16px; font-weight:600;'>
                    ✅ Score de Qualidade • ✅ PDF em CPU • ✅ Blocos Organizados
                </p>
            </div>
        </div>
    </div>
    """)
    
    with gr.Row(equal_height=False):
        with gr.Column(scale=1, min_width=450):
            gr.Markdown("### 💻 Cole seu Código-Fonte")
            
            language = gr.Dropdown(
                choices=["python", "javascript"],
                value="python",
                label="Linguagem"
            )
            
            code_input = gr.Code(
                label=None,
                language="python",
                lines=15
            )
            
            with gr.Row():
                analyze_btn = gr.Button(
                    "🔍 Analisar Código",
                    variant="primary",
                    size="lg"
                )
                clear_btn = gr.Button("🗑️ Limpar", size="lg")
            
            gr.Markdown("""
            <div style='background:#e8f5e9; border-radius:14px; padding:18px; margin-top:25px; font-size:14px; line-height:1.6;'>
                <p style='margin:0 0 12px 0; font-weight:600; color:#1b5e20; font-size:15px;'>ℹ️ Recursos:</p>
                <p style='margin:0 0 8px 0;'>• Score de qualidade (0-100)</p>
                <p style='margin:0 0 8px 0;'>• Análise por categorias (Segurança, Boas Práticas, Performance)</p>
                <p style='margin:0 0 8px 0;'>• Sugestões personalizadas de melhoria</p>
                <p style='margin:0 0 8px 0;'>• Relatório PDF completo</p>
                <p style='margin:12px 0 0 0; color:#d32f2f; font-weight:500; background:#ffcdd2; padding:10px; border-radius:10px;'>
                    ⚠️ Este é um assistente de código. Não substitui revisão humana completa.
                </p>
            </div>
            """)
        
        with gr.Column(scale=1, min_width=500):
            gr.Markdown("### 🎯 Resultado da Análise")
            result_output = gr.HTML(
                value="<div style='text-align:center; padding:50px 30px; color:#78909c; min-height:500px; background:#fafbfc; border-radius:18px;'><p style='font-size:24px; margin-bottom:20px; font-weight:600; color:#455a64;'>Aguardando código para análise...</p><p style='font-size:16px; opacity:0.85; max-width:600px; margin:0 auto; line-height:1.6;'>Cole seu código Python ou JavaScript para análise completa com score de qualidade, categorias organizadas e sugestões de melhoria.</p></div>"
            )
            
            gr.Markdown("### 💾 Código com Realce de Sintaxe")
            code_output = gr.HTML(
                value=highlight_code("# Aguardando código para análise...", "python")
            )
            
            gr.Markdown("### 📥 Download Relatório PDF")
            pdf_output = gr.File(
                label="📄 Baixar Relatório Completo em PDF",
                file_count="single",
                file_types=[".pdf"],
                interactive=False
            )
    
    # Atualizar linguagem do code editor
    def update_language(lang):
        return gr.Code(language=lang)
    
    language.change(update_language, inputs=[language], outputs=[code_input])
    
    # Funções de botão
    analyze_btn.click(
        review_code,
        inputs=[code_input, language],
        outputs=[result_output, code_output, pdf_output]
    )
    
    def clear_inputs():
        return "", "python", "<div style='text-align:center; padding:50px 30px; color:#78909c; min-height:500px; background:#fafbfc; border-radius:18px;'><p style='font-size:24px; margin-bottom:20px; font-weight:600; color:#455a64;'>Aguardando código para análise...</p><p style='font-size:16px; opacity:0.85; max-width:600px; margin:0 auto; line-height:1.6;'>Cole seu código Python ou JavaScript para análise completa com score de qualidade, categorias organizadas e sugestões de melhoria.</p></div>", highlight_code("# Aguardando código para análise...", "python"), None
    
    clear_btn.click(
        clear_inputs,
        inputs=[],
        outputs=[code_input, language, result_output, code_output, pdf_output]
    )

# Rodapé
gr.Markdown("""
<div style='text-align:center; margin-top:40px; padding:25px; color:#546e7a; font-size:14px; line-height:1.7; max-width:800px; margin-left:auto; margin-right:auto; border-top:1px solid #e0e0e0; background:#fafafa; border-radius:14px;'>
    <p style='margin:8px 0; font-weight:700; color:#1b5e20; font-size:16px;'>CodeReviewer v2.1 • Análise Completa de Código</p>
    
    <div style='display:flex; justify-content:center; gap:30px; flex-wrap:wrap; margin:20px 0; max-width:700px; margin-left:auto; margin-right:auto; font-size:13px;'>
        <div style='text-align:left; max-width:220px;'>
            <p style='font-weight:600; color:#1b5e20; margin:6px 0;'>📊 Funcionalidades</p>
            <p style='margin:4px 0; line-height:1.5;'>• Score de qualidade (0-100)<br>• Análise por categorias<br>• Classificação de risco<br>• Complexidade do código</p>
        </div>
        <div style='text-align:left; max-width:220px;'>
            <p style='font-weight:600; color:#1b5e20; margin:6px 0;'>📄 Relatório PDF</p>
            <p style='margin:4px 0; line-height:1.5;'>• Score geral<br>• Problemas por categoria<br>• Sugestões de melhoria<br>• 100% CPU - sem GPU</p>
        </div>
        <div style='text-align:left; max-width:220px;'>
            <p style='font-weight:600; color:#1b5e20; margin:6px 0;'>🚀 Aplicações</p>
            <p style='margin:4px 0; line-height:1.5;'>• Code reviews automatizados<br>• Educação em programação<br>• CI/CD pipelines<br>• Auditoria de segurança</p>
        </div>
    </div>
    
    <p style='margin:15px 0 0 0; padding-top:15px; border-top:1px dashed #bdbdbd; font-style:italic; color:#455a64; font-size:13px;'>
        ✨ Sistema de análise de código completo — diferencial competitivo para vagas de Engenheiro de IA/ML
    </p>
</div>
""")

if __name__ == "__main__":
    demo.launch()
