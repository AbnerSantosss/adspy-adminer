import type { Config } from 'tailwindcss'
import plugin from 'tailwindcss/plugin'

const config: Config = {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        border: 'hsl(var(--border))',
        input: 'hsl(var(--input))',
        ring: 'hsl(var(--ring))',
        background: 'hsl(var(--background))',
        foreground: 'hsl(var(--foreground))',
        primary: {
          DEFAULT: 'hsl(var(--primary))',
          foreground: 'hsl(var(--primary-foreground))',
        },
        secondary: {
          DEFAULT: 'hsl(var(--secondary))',
          foreground: 'hsl(var(--secondary-foreground))',
        },
        destructive: {
          DEFAULT: 'hsl(var(--destructive))',
          foreground: 'hsl(var(--destructive-foreground))',
        },
        muted: {
          DEFAULT: 'hsl(var(--muted))',
          foreground: 'hsl(var(--muted-foreground))',
        },
        accent: {
          DEFAULT: 'hsl(var(--accent))',
          foreground: 'hsl(var(--accent-foreground))',
        },
        popover: {
          DEFAULT: 'hsl(var(--popover))',
          foreground: 'hsl(var(--popover-foreground))',
        },
        card: {
          DEFAULT: 'hsl(var(--card))',
          foreground: 'hsl(var(--card-foreground))',
        },
        hero: {
          DEFAULT: 'hsl(var(--hero))',
          foreground: 'hsl(var(--hero-foreground))',
          muted: 'hsl(var(--hero-muted))',
          border: 'hsl(var(--hero-border))',
        },
        // Cores de estado ligadas ao tema (index.css): escuras no claro, claras no escuro.
        // Pares de estado (texto + fundo próprio). `bg-success-bg text-success`, `bg-danger-bg text-danger`...
        success: {
          DEFAULT: 'hsl(var(--success))',
          bg: 'hsl(var(--success-bg))',
        },
        warning: {
          DEFAULT: 'hsl(var(--warning))',
          bg: 'hsl(var(--warning-bg))',
        },
        danger: {
          DEFAULT: 'hsl(var(--danger))',
          bg: 'hsl(var(--danger-bg))',
        },
        info: {
          DEFAULT: 'hsl(var(--info))',
          bg: 'hsl(var(--info-bg))',
        },
        // Valor calculado por falta de dado: neutro, nunca alarmante.
        estimado: {
          DEFAULT: 'hsl(var(--estimado))',
          bg: 'hsl(var(--estimado-bg))',
        },
        // Superfície um degrau acima do cartão (bloco ou campo dentro de um cartão).
        elevado: 'hsl(var(--elevado))',
        aviso: {
          DEFAULT: 'hsl(var(--aviso))',
          foreground: 'hsl(var(--aviso-foreground))',
        },
        perigo: 'hsl(var(--perigo))',
        quente: 'hsl(var(--quente))',
        favorito: 'hsl(var(--favorito))',
        // Blocos da estrutura do anúncio (aba Anatomia), sempre com `text-bloco-foreground`.
        bloco: {
          foreground: 'hsl(var(--bloco-foreground))',
          gancho: 'hsl(var(--bloco-gancho))',
          problema: 'hsl(var(--bloco-problema))',
          solucao: 'hsl(var(--bloco-solucao))',
          prova: 'hsl(var(--bloco-prova))',
          oferta: 'hsl(var(--bloco-oferta))',
          garantia: 'hsl(var(--bloco-garantia))',
          urgencia: 'hsl(var(--bloco-urgencia))',
          chamada: 'hsl(var(--bloco-chamada))',
          outro: 'hsl(var(--bloco-outro))',
        },
        selo: {
          // Ligadas ao tema (index.css): no claro são mais escuras, para o texto do selo ter contraste.
          campeao: 'hsl(var(--selo-campeao) / <alpha-value>)',
          ascensao: 'hsl(var(--selo-ascensao) / <alpha-value>)',
          validado: 'hsl(var(--selo-validado) / <alpha-value>)',
          teste: 'hsl(var(--selo-teste) / <alpha-value>)',
          excampeao: 'hsl(var(--selo-excampeao) / <alpha-value>)',
        },
      },
      fontFamily: {
        sans: ['Inter Variable', 'Inter', 'ui-sans-serif', 'system-ui', '-apple-system', "'Segoe UI'", 'Roboto', "'Helvetica Neue'", 'Arial', 'sans-serif'],
        display: ['Montserrat Variable', 'Inter Variable', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
      fontSize: {
        // 11px: o menor tamanho permitido para texto. Troca os text-[10px]/text-[11px] soltos.
        '2xs': ['0.6875rem', { lineHeight: '1rem' }],
        // 13px: corpo de texto pequeno (no lugar de text-xs quando é frase, não selo ou legenda).
        corpo: ['0.8125rem', { lineHeight: '1.25rem' }],
      },
      borderRadius: {
        // Escala curta: 12 / 10 / 8 px (e 6 px para selos miúdos), toda ligada a --radius.
        xl: 'var(--radius-lg)',
        lg: 'var(--radius-lg)',
        md: 'var(--radius-md)',
        sm: 'var(--radius-sm)',
        DEFAULT: 'var(--radius-xs)',
      },
      // Tokens de movimento (index.css): `duration-estado ease-saida`, `duration-layout`...
      transitionDuration: {
        rapida: 'var(--dur-rapida)',
        estado: 'var(--dur-estado)',
        layout: 'var(--dur-layout)',
        recolhe: 'var(--dur-recolhe)',
      },
      // `saida` = entrada (ease-out), `recolhe` = saída (ease-in), `troca` = dentro da tela (inOut).
      transitionTimingFunction: {
        saida: 'var(--ease-saida)',
        recolhe: 'var(--ease-recolhe)',
        troca: 'var(--ease-troca)',
      },
      boxShadow: {
        elevado: 'var(--sombra-elevada)',
      },
      // Overlays (movimento-hyperframes §3): entrada com `ease-saida`, saída com `ease-recolhe` em ~75%
      // do tempo. O zoom usa a propriedade `scale` (soma-se ao translate de centralização do dialog
      // sem apagá-lo) e parte de `--zoom-de` (0,98; menus usam 0,97; 1 com movimento reduzido).
      keyframes: {
        'fade-in': { from: { opacity: '0' }, to: { opacity: '1' } },
        'fade-out': { from: { opacity: '1' }, to: { opacity: '0' } },
        'zoom-in-98': {
          from: { opacity: '0', scale: 'var(--zoom-de, 0.98)' },
          to: { opacity: '1', scale: '1' },
        },
        'zoom-out-98': {
          from: { opacity: '1', scale: '1' },
          to: { opacity: '0', scale: 'var(--zoom-de, 0.98)' },
        },
        'slide-in-right': {
          from: { transform: 'translateX(100%)' },
          to: { transform: 'translateX(0)' },
        },
        'slide-in-left': {
          from: { transform: 'translateX(-100%)' },
          to: { transform: 'translateX(0)' },
        },
        'slide-out-right': {
          from: { transform: 'translateX(0)' },
          to: { transform: 'translateX(100%)' },
        },
        'slide-out-left': {
          from: { transform: 'translateX(0)' },
          to: { transform: 'translateX(-100%)' },
        },
      },
      animation: {
        'fade-in': 'fade-in 0.15s var(--ease-saida)',
        'fade-out': 'fade-out 0.12s var(--ease-recolhe) forwards',
        'zoom-in-98': 'zoom-in-98 0.22s var(--ease-saida)',
        'zoom-out-98': 'zoom-out-98 0.16s var(--ease-recolhe) forwards',
        'menu-in': 'zoom-in-98 0.16s var(--ease-saida)',
        'menu-out': 'zoom-out-98 0.1s var(--ease-recolhe) forwards',
        'slide-in-right': 'slide-in-right 0.3s var(--ease-saida)',
        'slide-in-left': 'slide-in-left 0.3s var(--ease-saida)',
        'slide-out-right': 'slide-out-right 0.22s var(--ease-recolhe) forwards',
        'slide-out-left': 'slide-out-left 0.22s var(--ease-recolhe) forwards',
      },
    },
  },
  plugins: [
    // `toque:` vale no celular (até 639 px) e em qualquer tela cuja entrada principal é o dedo (tablet).
    // Mesma condição do `.tap-44` em index.css.
    plugin(({ addVariant }) => {
      addVariant('toque', '@media (max-width: 639px), (pointer: coarse)')
    }),
  ],
}

export default config
