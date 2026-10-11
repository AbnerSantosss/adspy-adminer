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
        success: 'hsl(var(--success))',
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
        sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', "'Segoe UI'", 'Roboto', "'Helvetica Neue'", 'Arial', 'sans-serif'],
      },
      fontSize: {
        // 11px: o menor tamanho permitido para texto. Troca os text-[10px]/text-[11px] soltos.
        '2xs': ['0.6875rem', { lineHeight: '1rem' }],
      },
      borderRadius: {
        // Escala curta: 12 / 10 / 8 px (e 6 px para selos miúdos), toda ligada a --radius.
        xl: 'var(--radius-lg)',
        lg: 'var(--radius-lg)',
        md: 'var(--radius-md)',
        sm: 'var(--radius-sm)',
        DEFAULT: 'var(--radius-xs)',
      },
      keyframes: {
        'fade-in': { from: { opacity: '0' }, to: { opacity: '1' } },
        'slide-in-right': {
          from: { transform: 'translateX(100%)' },
          to: { transform: 'translateX(0)' },
        },
        'slide-in-left': {
          from: { transform: 'translateX(-100%)' },
          to: { transform: 'translateX(0)' },
        },
      },
      animation: {
        'fade-in': 'fade-in 0.15s ease-out',
        'slide-in-right': 'slide-in-right 0.2s ease-out',
        'slide-in-left': 'slide-in-left 0.2s ease-out',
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
