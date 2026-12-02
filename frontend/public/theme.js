      (function() {
        try {
          const theme = localStorage.getItem('equifolio_theme') || 'light';
          const root = document.documentElement;
          if (theme === 'dark') {
            root.classList.remove('light');
            root.classList.add('dark');
            root.setAttribute('data-theme', 'dark');
            root.style.colorScheme = 'dark';
          } else {
            root.classList.remove('dark');
            root.classList.add('light');
            root.setAttribute('data-theme', 'light');
            root.style.colorScheme = 'light';
          }
        } catch (e) {}
      })();
