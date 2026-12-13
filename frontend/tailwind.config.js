/** Colour tokens come from the wireframe :root. */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#f4f5f7',
        surface: '#ffffff',
        ink: '#1d2330',
        muted: '#4a5365',
        line: '#b8bfcc',
        primary: { DEFAULT: '#1f4e8c', dark: '#163a69' },
        ok: { DEFAULT: '#14663a', bg: '#e3f3e8' },
        warn: { DEFAULT: '#7a4b00', bg: '#fff3d6', edge: '#b45f00' },
        err: { DEFAULT: '#9b1c1c', bg: '#fde8e8' },
        info: { DEFAULT: '#163a69', bg: '#e6eefa' },
        agent: { DEFAULT: '#4c2a85', bg: '#efe9fa' },
        def: { DEFAULT: '#3b4252', bg: '#e9eaee' },
        th: '#eceef3',
      },
      maxWidth: { wrap: '1100px' },
    },
  },
  plugins: [],
};
