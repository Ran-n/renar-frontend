#!/usr/bin/env python3
"""
Authors: Ran# <ran.hash@proton.me>
Created: 2026/07/08 12:46:12.345424
Revised: 2026/12/28 10:41:44.365285

Translation tables for the UI languages (see i18n/__init__.py).

Keys are the English source strings exactly as they appear in the code.
English itself is a normal entry (EN, built below from the other tables'
key set) rather than an implicit fallback of "no table found" — so it
stays a first-class, swappable language if DEFAULT_LANG/the fallback ever
changes to something other than English. When adding or renaming a
user-facing string, add/rename it in EVERY table below (EN included, via
the other tables' keys — see EN's definition).
"""
# File-size reason: over 500 lines because it is one flat string table, one row per UI string
# in every locale. Recorded as the translations-table exception in BACKLOG.md B45.

GL = {
    "That file is empty": "Ese ficheiro está baleiro",
    "{eps}/{total} episode · {pct}%": "{eps}/{total} episodio · {pct}%",
    "That was the last episode known so far": "Ese era o último episodio coñecido ata agora",
    # library
    "Refresh": "Recargar",
    # days of the week
    "Monday": "luns",
    "Tuesday": "martes",
    "Wednesday": "mércores",
    "Thursday": "xoves",
    "Friday": "venres",
    "Saturday": "sábado",
    "Sunday": "domingo",
    "Mon": "lun",
    "Tue": "mar",
    "Wed": "mér",
    "Thu": "xov",
    "Fri": "ven",
    "Sat": "sáb",
    "Sun": "dom",
    # lists and notifications
    "Delete all notifications?": "Eliminar todas as notificacións?",
    "Move up": "Subir",
    "Move down": "Baixar",
    # comments and menus
    "Delete this comment?": "Eliminar este comentario?",
    "Delete your review?": "Eliminar a túa recensión?",
    "This can't be undone.": "Isto non se pode desfacer.",
    "More options": "Máis opcións",
    # stats
    "Total watch time": "Tempo total de visionado",
    # confirmations and title screen
    "Unmark the whole season?": "Desmarcar toda a tempada?",
    "Unmark the whole show?": "Desmarcar toda a serie?",
    "Its episodes lose their watch dates, ratings and rewatches.": (
        "Os seus episodios perden as datas de visionado, as valoracións e as repeticións."
    ),
    "Unmark": "Desmarcar",
    "{n} min": "{n} min",
    "~{n} min/ep": "~{n} min/ep.",
    # rewatch history
    "Remove this rewatch?": "Eliminar esta repetición?",
    # episode screen
    "Could not load what you have watched": "Non se puido cargar o que xa viches",
    # sign-up verification
    "Try again": "Tentar de novo",
    "The verification took too long": "A verificación tardou demasiado",
    # reviews
    "Could not load reviews": "Non se puideron cargar as recensións",
    "Edit review": "Editar recensión",
    "No reviews yet": "Aínda non hai recensións",
    "Reviews": "Recensións",
    "Review": "Recensión",
    "Write a review": "Escribir unha recensión",
    "Write your review…": "Escribe a túa recensión…",
    # custom lists
    "1 title": "1 título",
    "Add to list": "Engadir á lista",
    "Add to list…": "Engadir á lista…",
    'Added to "{name}"': 'Engadido a "{name}"',
    "Could not load list": "Non se puido cargar a lista",
    "Could not load lists": "Non se puideron cargar as listas",
    "Delete list?": "Eliminar lista?",
    "List": "Lista",
    "My Lists": "As miñas listas",
    "Name is required": "O nome é obrigatorio",
    "New list": "Nova lista",
    "New list…": "Nova lista…",
    "No lists yet": "Aínda non hai listas",
    "Rename": "Renomear",
    "Rename list": "Renomear lista",
    "This list is empty": "Esta lista está baleira",
    'This removes "{name}". The titles in it stay in your library.': (
        'Isto elimina "{name}". Os títulos da lista quedan na túa biblioteca.'
    ),
    "Your custom collections of titles": "As túas coleccións personalizadas de títulos",
    "{n} titles": "{n} títulos",
    # navigation
    "Library": "Biblioteca",
    "Explore": "Explorar",
    "Upcoming": "Próximos",
    "Stats": "Estatísticas",
    "Profile": "Perfil",
    # auth
    "Username or email": "Nome de usuario ou correo",
    "Password": "Contrasinal",
    "Server": "Servidor",
    "e.g. http://192.168.0.50:8000 from your phone": "p. ex. http://192.168.0.50:8000 desde o teu móbil",
    "Fill in both fields": "Enche os dous campos",
    "Cannot reach {url}. Check the server address": "Non se pode conectar con {url}. Comproba o enderezo do servidor",
    "Your films, shows & books in one place": "Os teus filmes, series e libros nun só lugar",
    "Log in": "Iniciar sesión",
    "No account? Register": "Non tes conta? Rexístrate",
    "{n} more taps to reveal server settings": "{n} toques máis para amosar a configuración do servidor",
    "{n} more tap to reveal server settings": "{n} toque máis para amosar a configuración do servidor",
    "{n} more taps to hide server settings": "{n} toques máis para agochar a configuración do servidor",
    "{n} more tap to hide server settings": "{n} toque máis para agochar a configuración do servidor",
    "Username": "Nome de usuario",
    "Email": "Correo electrónico",
    "Password (min 8 chars)": "Contrasinal (mín. 8 caracteres)",
    "Invite code": "Código de convite",
    "Registration is currently closed": "O rexistro está pechado neste momento",
    "Fill in all fields": "Enche todos os campos",
    "Verifying you're human…": "Verificando que non es un robot…",
    "Verified: you're human": "Verificado: non es un robot",
    "Open verification": "Abrir verificación",
    "Complete verification in the browser tab that just opened": (
        "Completa a verificación no separador do navegador que se acaba de abrir"
    ),
    "Success!": "Feito!",
    "Verification not complete. Try again": "Verificación incompleta. Téntao de novo",
    "Cannot reach server. Is the backend running?": "Non se pode conectar co servidor. Está a funcionar o backend?",
    "Too many attempts. Please wait a moment and try again": (
        "Demasiados intentos. Agarda un momento e téntao de novo"
    ),
    "Access blocked. Contact support if this persists": (
        "Acceso bloqueado. Contacta co servizo de asistencia se isto continúa"
    ),
    "Create account": "Crear conta",
    "Register": "Rexistrarse",
    "Back to login": "Volver ao inicio de sesión",
    "Wrong authenticator code": "Código do autenticador incorrecto",
    "An authenticator is already on for this account": "Esta conta xa ten un autenticador activado",
    "Start the authenticator set-up again": "Comeza de novo a configuración do autenticador",
    "An account with a role must keep its authenticator": "Unha conta cun rol debe manter o seu autenticador",
    "This account has no authenticator": "Esta conta non ten autenticador",
    "Recovery codes": "Códigos de recuperación",
    (
        "Each of these codes signs you in once if you lose your authenticator. Keep them somewhere safe: they are "
        "shown only now."
    ): (
        "Cada un destes códigos permíteche entrar unha vez se perdes o autenticador. Gárdaos nun lugar seguro: só se "
        "amosan agora."
    ),
    "Copy": "Copiar",
    "I saved them": "Xa os gardei",
    "Turn on": "Activar",
    "Code": "Código",
    "Scan this QR code with your authenticator app, or type the key into it, then enter the 6-digit code it shows.": (
        "Escanea este código QR coa túa app de autenticación, ou escribe nela a clave, e logo introduce o código de 6"
        " díxitos que amosa."
    ),
    "Sign in": "Entrar",
    "Enter the 6-digit code from your authenticator app, or one of your recovery codes.": (
        "Introduce o código de 6 díxitos da túa app de autenticación, ou un dos teus códigos de recuperación."
    ),
    "Authenticator code": "Código do autenticador",
    "Set up an authenticator": "Configura un autenticador",
    "Your account needs an authenticator before it can sign in.": (
        "A túa conta necesita un autenticador para poder entrar."
    ),
    "This sign-in has expired; sign in again": "Este inicio de sesión caducou; entra de novo",
    "Authenticator: off": "Autenticador: desactivado",
    "Authenticator: on": "Autenticador: activado",
    "Enter your password to set up an authenticator.": "Introduce o teu contrasinal para configurar un autenticador.",
    "Enter your current password": "Introduce o teu contrasinal actual",
    "Turn it on and signing in asks for a code from your authenticator app after the password.": (
        "Actívao e ao entrar pedirase un código da túa app de autenticación despois do contrasinal."
    ),
    "New recovery codes": "Novos códigos de recuperación",
    "Your account needs it, so it can't be turned off.": "A túa conta necesítao, así que non se pode desactivar.",
    "Turn off": "Desactivar",
    "Enter a current code from your authenticator app": "Introduce un código actual da túa app de autenticación",
    "{n} recovery codes left": "Quedan {n} códigos de recuperación",
    "1 recovery code left": "Queda 1 código de recuperación",
    "Security": "Seguridade",
    "Ask for a code from an authenticator app when signing in": "Pedir un código dunha app de autenticación ao entrar",
    "Back": "Atrás",
    "Please log in again to continue.": "Inicia sesión de novo para continuar.",
    "6-digit code": "Código de 6 díxitos",
    "We sent a confirmation code to your email.": "Enviámosche un código de confirmación ao teu correo.",
    "Enter the 6-digit code": "Introduce o código de 6 díxitos",
    "Now check your new email address for another code.": "Agora busca outro código no teu novo correo.",
    "A new code was sent to your new email address": "Enviouse un novo código ao teu novo correo electrónico",
    "Your email is changed. Log in with the new one.": "O teu correo xa está cambiado. Inicia sesión co novo.",
    "A new code has been sent": "Enviouse un novo código",
    "Resend code": "Reenviar código",
    "Resend code ({seconds}s)": "Reenviar código ({seconds}s)",
    "Wait {seconds}s to resend": "Agarda {seconds}s para reenviar",
    "Send code": "Enviar código",
    "Not {username}? Sign out": "Non es {username}? Pechar sesión",
    "Confirm your email": "Confirma o teu correo",
    "Confirm": "Confirmar",
    "We sent a code to {email}": "Enviámosche un código a {email}",
    "This code is no longer valid. Send a new one below.": (
        "Este código xa non é válido. Envía un novo a continuación."
    ),
    "Request a new code below to confirm your email.": (
        "Solicita un novo código a continuación para confirmar o teu correo."
    ),
    "Wrong email? Edit": "Correo incorrecto? Editar",
    "Edit email address": "Editar enderezo de correo",
    "Enter an email address": "Introduce un enderezo de correo",
    "Your account has been created and you can already log in, but you have {days} days to confirm your email. "
    "After that you won't be able to log in until you confirm, and an unconfirmed account is deleted after "
    "{cleanup_days} days.": (
        "A túa conta xa foi creada e podes iniciar sesión, pero tes {days} días para confirmar o teu correo. Despois "
        "diso non poderás iniciar sesión ata que o confirmes, e unha conta sen confirmar elimínase pasados "
        "{cleanup_days} días."
    ),
    "You have {days} days left to confirm your email, or you won't be able to log in. Unconfirmed "
    "accounts are deleted after {cleanup_days} days.": (
        "Quédanche {days} días para confirmar o teu correo, ou non poderás iniciar sesión. As contas sen "
        "confirmar elimínanse pasados {cleanup_days} días."
    ),
    "Your account exists, but the {days}-day grace period to confirm your email has passed, so you "
    "can't log in until you confirm it. Unconfirmed accounts are deleted after {cleanup_days} days.": (
        "A túa conta existe, pero o período de graza de {days} días para confirmar o teu correo xa "
        "pasou, así que non podes iniciar sesión ata que o confirmes. As contas sen confirmar "
        "elimínanse pasados {cleanup_days} días."
    ),
    "Your email doesn't have to be confirmed. You can verify it here anytime, but there's no obligation to.": (
        "O teu correo non precisa confirmación. Podes verificalo aquí cando queiras, pero non hai ningunha obriga de "
        "facelo."
    ),
    "Verify email": "Verificar correo",
    "Account deletion pending": "Eliminación de conta pendente",
    "Account scheduled for deletion. You can cancel any time before then": (
        "A eliminación da conta está programada. Podes cancelala en calquera momento antes"
    ),
    "Confirm your email address": "Confirma o teu enderezo de correo",
    "Dismiss": "Pechar",
    "Optional, with no obligation to confirm": "Opcional, sen obriga de confirmar",
    "This account is scheduled for permanent deletion.": (
        "Esta conta está programada para a súa eliminación definitiva."
    ),
    "This account will be permanently deleted in {days} days.": (
        "Esta conta eliminarase definitivamente en {days} días."
    ),
    "Press back again to exit": "Preme atrás outra vez para saír",
    # statuses & feed verbs
    "Planned": "Pendente",
    "In progress": "En curso",
    "Paused": "En pausa",
    "Finished": "Rematado",
    "Recent activity": "Actividade recente",
    "Dropped": "Abandonado",
    "All": "Todo",
    "wants to watch": "quere ver",
    "is watching": "está a ver",
    "paused": "pausou",
    "finished": "rematou",
    "dropped": "abandonou",
    # show production status
    "Airing": "En emisión",
    "Ended": "Rematada",
    "Canceled": "Cancelada",
    "In production": "En produción",
    # season/episode air status
    "Unaired": "Sen emitir",
    "Aired": "Emitida",
    "Airs on {date}": "Emítese o {date}",
    # shared
    "Cancel": "Cancelar",
    "Save": "Gardar",
    "Remove rating": "Eliminar valoración",
    "Close": "Pechar",
    "Cannot reach server": "Non se pode conectar co servidor",
    "Films": "Filmes",
    "TV Shows": "Series",
    "Status": "Estado",
    "Notifications": "Notificacións",
    # library
    "Search your library…": "Busca na túa biblioteca…",
    "Search films & shows…": "Busca filmes e series…",
    "Books": "Libros",
    "Search films, shows & books…": "Busca filmes, series e libros…",
    "Rating": "Valoración",
    "Notes": "Notas",
    "Enter a rating from 1 to 100": "Escribe unha valoración de 1 a 100",
    "Allow the camera to read the ISBN barcode on a book": (
        "Permite que a cámara lea o código de barras ISBN dun libro"
    ),
    "Look up": "Buscar",
    "Scan barcode": "Escanear o código de barras",
    "Scan a book's barcode": "Escanea o código de barras dun libro",
    "Point the camera at the barcode on the back of the book": (
        "Apunta a cámara ao código de barras da contracapa do libro"
    ),
    "Couldn't scan the barcode": "Non se puido ler o código de barras",
    "Search by title": "Buscar por título",
    "That's not a book barcode": "Ese código de barras non é dun libro",
    "Type the ISBN": "Escribe o ISBN",
    "Light on or off": "Acender ou apagar a luz",
    "Use this edition": "Usar esta edición",
    "Choose your edition": "Escolle a túa edición",
    "Edition: {details}": "Edición: {details}",
    "No editions listed": "Non hai edicións listadas",
    "Other languages": "Outras linguas",
    "Show more": "Amosar máis",
    "{n} pages (your count)": "{n} páxinas (o meu reconto)",
    "1 page (your count)": "1 páxina (o meu reconto)",
    "Guessed": "Adiviñada",
    "Scanned": "Escaneada",
    "On screen": "Na pantalla",
    "Based on the book": "Baseada no libro",
    "Based on part of this book": "Baseada en parte deste libro",
    "Based on the full work": "Baseada na obra completa",
    "Also a film": "Tamén un filme",
    "Also a series": "Tamén unha serie",
    "Also on screen": "Tamén na pantalla",
    "In your library": "Na túa biblioteca",
    "Books read": "Libros lidos",
    "Reading now": "Lendo agora",
    "Pages read": "Páxinas lidas",
    "Book": "Libro",
    "Want to read": "Quero ler",
    "Reading": "Lendo",
    "Read": "Lido",
    "wants to read": "quere ler",
    "is reading": "está lendo",
    "finished reading": "rematou de ler",
    "Page": "Páxina",
    "pages": "páxinas",
    "{n} pages": "{n} páxinas",
    "{n} page": "{n} páxina",
    "My edition": "A miña edición",
    "Enter a page number": "Escribe un número de páxina",
    "Page {n} of {total}": "Páxina {n} de {total}",
    "Page {n}": "Páxina {n}",
    "p. {n}/{total}": "p. {n}/{total}",
    "+10": "+10",
    "+25": "+25",
    "Page {n} of {total} · {percent}%": "Páxina {n} de {total} · {percent}%",
    "Your library is empty": "A túa biblioteca está baleira",
    "Explore to find movies and shows to track.": "Explora para atopar filmes e series que seguir.",
    "No matches for this filter": "Sen resultados para este filtro",
    "Try a different tab, or clear the filters to see your whole library.": (
        "Proba outro separador, ou limpa os filtros para ver toda a túa biblioteca."
    ),
    "Clear filters": "Limpar filtros",
    "Clear search": "Limpar a busca",
    'Search Explore for "{query}"': 'Buscar "{query}" en Explorar',
    "Favorite": "Favorito",
    "Unfavorite": "Quitar de favoritos",
    "Edit": "Editar",
    "Open link": "Abrir ligazón",
    "Already in your library": "Xa está na túa biblioteca",
    "Delete": "Eliminar",
    "Watched next episode": "Vin o seguinte episodio",
    "Episodes watched": "Episodios vistos",
    "Show favorites only": "Amosar só favoritos",
    # explore
    'Added "{title}" to your library': 'Engadiuse "{title}" á túa biblioteca',
    "Add to library": "Engadir á biblioteca",
    "Trending": "Tendencias",
    "Popular": "Popular",
    # upcoming
    "TODAY": "HOXE",
    "1 DAY": "1 DÍA",
    "{n} DAYS": "{n} DÍAS",
    "{n} WK": "{n} SEM.",
    "{n} WKS": "{n} SEM.",
    "{n} MO": "{n} MES",
    "{n} MOS": "{n} MESES",
    "Film release": "Estrea do filme",
    "Nothing upcoming.\nShows you track will appear here when new episodes are scheduled.": (
        "Non hai nada próximo.\nAs series que sigas aparecerán aquí cando se programen novos episodios."
    ),
    "Load older": "Cargar máis antigos",
    "Loading…": "Cargando…",
    # stats
    "Could not load stats": "Non se puideron cargar as estatísticas",
    "TOTAL WATCH TIME": "TEMPO TOTAL DE VISIONADO",
    "y": "a",
    "mo": "mes",
    "d": "d",
    "h": "h",
    "m": "min",
    "Overview": "Resumo",
    "Films watched": "Filmes vistos",
    "Shows completed": "Series rematadas",
    "Watching now": "Vendo agora",
    "Avg rating": "Valoración media",
    "Activity": "Actividade",
    "Eps · 7 days": "Ep. · 7 días",
    "Eps · 30 days": "Ep. · 30 días",
    "Current streak": "Racha actual",
    "Longest streak": "Mellor racha",
    "Most active day: {day}": "Día máis activo: {day}",
    "Most watched shows": "Series máis vistas",
    # title & episode pages
    "Details": "Detalles",
    "Episodes {avg}/100 ({n} rated)": "Episodios {avg}/100 ({n} valorados)",
    "Combined: {score}": "Combinada: {score}",
    'Marked "{title}" as rewatched': 'Rexistrouse unha repetición de "{title}"',
    "Tap to log a rewatch · long-press to see/remove past rewatches": (
        "Toca para rexistrar unha repetición · mantén premido para ver/eliminar repeticións pasadas"
    ),
    "Mark this as finished before rewatching it": "Marca isto como rematado antes de repetilo",
    "Watch this episode before rewatching it": "Mira este episodio antes de repetilo",
    "No rewatches yet": "Aínda sen repeticións",
    "Could not load rewatches": "Non se puideron cargar as repeticións",
    "Remove this rewatch": "Eliminar esta repetición",
    "Could not remove that rewatch. Please try again.": "Non se puido eliminar esa repetición. Téntao de novo.",
    "Rewatch": "Repetir",
    "{n}×": "{n}×",
    "Episodes": "Episodios",
    "This show isn't linked to the catalog, so episodes and poster are unavailable.": (
        "Esta serie non está ligada ao catálogo, así que os episodios e o cartel non están dispoñibles."
    ),
    "Link to catalog": "Ligar ao catálogo",
    "Search": "Buscar",
    "No matches found": "Non se atoparon resultados",
    'Linked to "{title}"': 'Ligado a "{title}"',
    "Season": "Tempada",
    "{name} · {n} eps": "{name} · {n} ep.",
    "{name} · {n} ep": "{name} · {n} ep.",
    "{n} episodes": "{n} episodios",
    "1 episode": "1 episodio",
    "1 season": "1 tempada",
    "Could not load episodes": "Non se puideron cargar os episodios",
    "Mark watched": "Marcar como visto",
    "Tap to unmark · long-press to log a rewatch": (
        "Toca para desmarcar · mantén premido para rexistrar unha repetición"
    ),
    "Tap to undo last rewatch · long-press to log another": (
        "Toca para desfacer a última repetición · mantén premido para rexistrar outra"
    ),
    "Rate": "Valorar",
    "Rating removed": "Valoración eliminada",
    "Your rating": "A túa valoración",
    "Your rating: {rating}/100": "A túa valoración: {rating}/100",
    "Rate {name}": "Valorar {name}",
    "Mark season watched": "Marcar a tempada como vista",
    "Unmark season as watched": "Desmarcar a tempada como vista",
    "Mark whole show watched": "Marcar toda a serie como vista",
    "Unmark whole show as watched": "Desmarcar toda a serie como vista",
    "Mark earlier episodes too?": "Marcar tamén os episodios anteriores?",
    "You skipped {count} unwatched episode(s) before this one. Mark them as watched as well?": (
        "Saltaches {count} episodio(s) sen ver antes deste. Queres marcalos tamén como vistos?"
    ),
    "No, just this one": "Non, só este",
    "Mark them too": "Marcalos tamén",
    "Could not mark all earlier episodes. Please try again": (
        "Non se puideron marcar todos os episodios anteriores. Téntao de novo"
    ),
    "Unmark later episodes too?": "Desmarcar tamén os episodios posteriores?",
    "{count} later episode(s) are still marked watched. Unmark them as well?": (
        "{count} episodio(s) posteriores seguen marcados como vistos. Queres desmarcalos tamén?"
    ),
    "Unmark them too": "Desmarcalos tamén",
    "Could not unmark all later episodes. Please try again": (
        "Non se puideron desmarcar todos os episodios posteriores. Téntao de novo"
    ),
    "Could not mark season(s) {seasons}. Please try again": (
        "Non se puideron marcar as tempadas {seasons}. Téntao de novo"
    ),
    "Cast & crew": "Reparto e equipo",
    "Director": "Director",
    "Creator": "Creador",
    "Comments": "Comentarios",
    "{eps}/{total} episodes · {pct}%": "{eps}/{total} episodios · {pct}%",
    "Could not load this title": "Non se puido cargar este título",
    "{seasons} seasons": "{seasons} tempadas",
    "{start}–present": "{start}–presente",
    "{count} ratings": "{count} valoracións",
    "1 rating": "1 valoración",
    "Renar · 1 rating": "Renar · 1 valoración",
    "1 ep": "1 ep.",
    "1 ep · 7d · {streak}d streak": "1 ep. · 7d · {streak}d de racha",
    "New episode: {show}": "Novo episodio: {show}",
    "{code} · {name} · aired {date}": "{code} · {name} · emitido o {date}",
    "Renar · {count} ratings": "Renar · {count} valoracións",
    "TMDB · {count} votes": "TMDB · {count} votos",
    "Episode": "Episodio",
    "Season {n}": "Tempada {n}",
    "Episode {n}": "Episodio {n}",
    "Compact": "Compacto",
    "Abbreviated": "Abreviado",
    "Always S01E05": "Sempre S01E05",
    "Rings": "Aneis",
    "Capsule bar": "Barra cápsula",
    "Percent chips": "Fichas de porcentaxe",
    "Full text": "Texto completo",
    "Episode not found": "Non se atopou o episodio",
    "Guest cast": "Reparto convidado",
    "Could not load this episode": "Non se puido cargar este episodio",
    # notifications
    "Mark all read": "Marcar todo como lido",
    "Mark as read": "Marcar como lido",
    "Read again": "Ler de novo",
    "Delete all": "Eliminar todo",
    "No notifications yet.\nNew episodes of shows you track will show up here.": (
        "Aínda non hai notificacións.\nOs novos episodios das series que sigas aparecerán aquí."
    ),
    # social
    "Find people": "Buscar xente",
    "Feed": "Novidades",
    "Find": "Buscar",
    "Following": "Seguindo",
    "Social": "Social",
    "Your feed is empty. Follow people in Find!": "Aínda non hai novidades. Segue xente en Buscar!",
    "Follow": "Seguir",
    "Unfollow": "Deixar de seguir",
    "No users found": "Non se atoparon usuarios",
    "You are not following anyone yet": "Aínda non segues a ninguén",
    "{eps}/{total} eps": "{eps}/{total} ep.",
    "{eps}/1 ep": "{eps}/1 ep.",
    "1 saved": "1 gardado",
    "{n} saved": "{n} gardados",
    "1 follower": "1 seguidor",
    "{n} followers": "{n} seguidores",
    "1 following": "1 seguindo",
    "{n} following": "{n} seguindo",
    "{eps} eps": "{eps} ep.",
    "TV Show · Episode grades": "Serie · Notas dos episodios",
    "TV Show · Season": "Serie · Tempada",
    # user profile
    "{time} watched": "{time} visto",
    "Nothing saved yet": "Aínda non hai nada gardado",
    # comments
    "Write a comment…": "Escribe un comentario…",
    # episode grade grid
    "Share episode grades": "Compartir as notas dos episodios",
    "My grades": "As miñas notas",
    "Renar average": "Media de Renar",
    "TMDB average": "Media de TMDB",
    "Could not load episode grades": "Non se puideron cargar as notas dos episodios",
    "No episodes to show yet": "Aínda non hai episodios que amosar",
    # share card rating
    "My rating on share cards": "A miña valoración nas imaxes compartidas",
    "Share images show your own rating instead of the community average.": (
        "As imaxes que compartes amosan a túa valoración en vez da media da comunidade."
    ),
    # library page size
    "Library page size": "Tamaño de páxina da biblioteca",
    "Items loaded at a time while you scroll your library.": (
        "Elementos que se cargan de cada vez ao percorrer a túa biblioteca."
    ),
    "Choose how many items load at a time with Premium": "Escolle cantos elementos se cargan de cada vez con Premium",
    "Could not save this setting": "Non se puido gardar esta opción",
    "Still saving the last change.": "Aínda se está a gardar o último cambio.",
    # season rating
    "Rate season": "Valorar a tempada",
    "Season rating: {n}": "Valoración da tempada: {n}",
    "Season finished. You can rate it now": "Tempada rematada. Xa podes valorala",
    # diary
    "Diary": "Diario",
    "Everything you watched, day by day": "Todo o que viches, día a día",
    "From": "Desde",
    "To": "Ata",
    "Clear dates": "Limpar datas",
    "Nothing watched yet": "Aínda non viches nada",
    "Nothing watched matches these filters": "Nada do que viches coincide con estes filtros",
    # comments (cont.)
    "Newest first": "Máis recentes primeiro",
    "Oldest first": "Máis antigos primeiro",
    # month abbreviations (media_labels.format_date)
    "Jan": "xan",
    "{day} {month} {year}": "{day} {month} {year}",
    "Feb": "feb",
    "Mar": "mar",
    "Apr": "abr",
    "May": "maio",
    "Jun": "xuñ",
    "Jul": "xul",
    "Aug": "ago",
    "Sep": "set",
    "Oct": "out",
    "Nov": "nov",
    "Dec": "dec",
    "Could not load comments": "Non se puideron cargar os comentarios",
    "Load more comments": "Cargar máis comentarios",
    "No comments yet. Be the first!": "Aínda non hai comentarios. Escribe o primeiro!",
    "Reply": "Responder",
    "Deleted comment": "Comentario eliminado",
    "Write a reply…": "Escribe unha resposta…",
    "1 reply": "1 resposta",
    "{n} replies": "{n} respostas",
    "Hide replies": "Agochar respostas",
    "Report": "Denunciar",
    "Unreport": "Retirar denuncia",
    "Comment reported": "Comentario denunciado",
    "Report removed": "Denuncia retirada",
    # blocking, and reporting reviews and profiles
    "Review reported": "Recensión denunciada",
    "Profile reported": "Perfil denunciado",
    "Block": "Bloquear",
    "Block author": "Bloquear autor",
    "Block {username}?": "Bloquear a {username}?",
    "You won't see each other's comments, reviews or profile, and you'll stop following each other.": (
        "Non veredes os comentarios, as recensións nin o perfil do outro, e deixaredes de seguirvos."
    ),
    "{username} blocked": "{username} bloqueado",
    "{username} unblocked": "{username} desbloqueado",
    "Blocked users": "Usuarios bloqueados",
    "Unblock": "Desbloquear",
    "Badges": "Insignias",
    "Badge": "Insignia",
    "No badges yet": "Aínda non hai insignias",
    "You earned a badge": "Conseguiches unha insignia",
    "View badge": "Ver a insignia",
    "Show all {n}": "Amosar as {n}",
    "Earned {date}": "Conseguida o {date}",
    "Silver": "Prata",
    "Gold": "Ouro",
    "On air": "En antena",
    "Binge": "Maratón",
    "Premiere night": "Noite de estrea",
    "Finale": "Gran final",
    "Daily streak": "Racha diaria",
    "Daily streak: {days} · longest {longest}": "Racha diaria: {days} · a máis longa {longest}",
    "{n} day": "{n} día",
    "{n} days": "{n} días",
    "{n} day in a row": "{n} día seguido",
    "{n} days in a row": "{n} días seguidos",
    "An episode within a day of airing": "Un episodio no día da súa emisión ou no seguinte",
    "{n} episodes within a day of airing": "{n} episodios no día da súa emisión ou no seguinte",
    "An episode in 24 hours": "Un episodio en 24 horas",
    "{n} episodes in 24 hours": "{n} episodios en 24 horas",
    "A season premiere within a day of airing": "Unha estrea de tempada no día da súa emisión ou no seguinte",
    "Season premieres of {n} shows within a day of airing": (
        "Estreas de tempada de {n} series no día da súa emisión ou no seguinte"
    ),
    "A series finale within a day of airing": "O final dunha serie no día da súa emisión ou no seguinte",
    "{n} series finales within a day of airing": "Os finais de {n} series no día da súa emisión ou no seguinte",
    "You haven't blocked anyone": "Non bloqueaches a ninguén",
    "Like": "Gústame",
    "Unlike": "Quitar gústame",
    # profile
    "Saved": "Gardados",
    "Watched": "Visto",
    "Followers": "Seguidores",
    "Could not load profile": "Non se puido cargar o perfil",
    "Account": "Conta",
    "Edit profile": "Editar o perfil",
    "Name, email and photo": "Nome, correo e foto",
    "Change password": "Cambiar o contrasinal",
    "Activity feed": "Fío de actividade",
    "Appearance": "Aparencia",
    "Theme": "Tema",
    "Language": "Idioma",
    "Session": "Sesión",
    "Sign out": "Pechar sesión",
    "About": "Acerca de",
    "Server version": "Versión do servidor",
    # in-app update (Profile → App version)
    "{current} · {latest} available": "{current} · {latest} dispoñible",
    "Update": "Actualizar",
    "Downloading… {percent}%": "Descargando… {percent}%",
    "Renar {version} is available": "Renar {version} está dispoñible",
    # desktop in-app updater (Settings › Updates, the banner)
    "Renar {version} is installed. It starts when you close Renar.": (
        "Renar {version} está instalado. Arranca cando peches Renar."
    ),
    "Ready to install": "Listo para instalar",
    "Not checked yet": "Sen comprobar aínda",
    "This copy was built from source. Update it with git pull and a new build.": (
        "Esta copia compilouse desde o código fonte. Actualízaa con git pull e unha nova compilación."
    ),
    "Up to date. Checked at {time}.": "Está ao día. Comprobado ás {time}.",
    "Renar {version} has no build for this system yet.": (
        "Renar {version} aínda non ten compilación para este sistema."
    ),
    "Renar {version} isn't signed with Renar's release key, so it isn't offered.": (
        "Renar {version} non está asinado coa chave de publicación de Renar, así que non se ofrece."
    ),
    "Renar {version} is skipped.": "Omítese Renar {version}.",
    "The download stopped getting data, so it wasn't installed. Try again.": (
        "A descarga deixou de recibir datos, así que non se instalou. Téntao de novo."
    ),
    "The download took longer than 30 minutes and was stopped. Try again.": (
        "A descarga tardou máis de 30 minutos e detívose. Téntao de novo."
    ),
    "This build can't check downloads, so the update wasn't installed.": (
        "Esta versión non pode comprobar as descargas, así que a actualización non se instalou."
    ),
    "No permission to update Renar, so it wasn't changed.": (
        "Non hai permiso para actualizar Renar, así que non se cambiou."
    ),
    "The update is already being installed.": "A actualización xa se está instalando.",
    "No downloaded update is ready to install. Tap Update first.": (
        "Non hai ningunha actualización descargada lista para instalar. Toca primeiro Actualizar."
    ),
    "Couldn't install the update, so Renar is unchanged. Get the new version from {url}.": (
        "Non se puido instalar a actualización, así que Renar segue igual. Descarga a nova versión desde {url}."
    ),
    "Update and restart": "Actualizar e reiniciar",
    "Check for updates automatically": "Buscar actualizacións automaticamente",
    "Check now": "Buscar agora",
    "Skip this version": "Omitir esta versión",
    "Stop skipping": "Deixar de omitir",
    "Updates": "Actualizacións",
    "The download didn't match its checksum or size, so it wasn't installed. Try again.": (
        "A descarga non coincide coa suma de comprobación nin co tamaño, así que non se instalou. Téntao de novo."
    ),
    "The download isn't signed with Renar's release key, so it wasn't installed.": (
        "A descarga non está asinada coa chave de publicación de Renar, así que non se instalou."
    ),
    "Couldn't download the update. Check your connection and try again.": (
        "Non se puido descargar a actualización. Comproba a conexión e téntao de novo."
    ),
    "The download took longer than 30 minutes and was stopped. Tap Update to continue where it stopped.": (
        "A descarga tardou máis de 30 minutos e detívose. Toca Actualizar para seguir onde quedou."
    ),
    "The update is larger than 200 MB, so it wasn't downloaded.": (
        "A actualización pesa máis de 200 MB, así que non se descargou."
    ),
    "A newer version is larger than 200 MB, so Renar can't download it here.": (
        "Unha versión nova pesa máis de 200 MB, así que Renar non a pode descargar aquí."
    ),
    "The update's download address isn't https, so it wasn't downloaded.": (
        "O enderezo de descarga da actualización non é https, así que non se descargou."
    ),
    "A newer version's download address isn't https, so Renar won't download it.": (
        "O enderezo de descarga dunha versión nova non é https, así que Renar non a descargará."
    ),
    "Couldn't check for updates. Try again later.": ("Non se puido buscar actualizacións. Téntao máis tarde."),
    "A plain-http server address saved by an older version was removed: this app uses https servers only.": (
        "Quitouse un enderezo de servidor en http simple gardado "
        "por unha versión anterior: a app usa só servidores https."
    ),
    "Allow Renar to install updates, then tap Update again.": (
        "Permite que Renar instale actualizacións e despois toca Actualizar de novo."
    ),
    "Couldn't start the installer.": "Non se puido abrir o instalador.",
    "Checked and ready. If Play Protect blocks it, tap More details, then Install anyway.": (
        "Comprobada e lista. Se Play Protect a bloquea, toca Máis detalles e despois Instalar igualmente."
    ),
    "Unavailable": "Non dispoñible",
    "Current password": "Contrasinal actual",
    "New password (min 8 chars)": "Novo contrasinal (mín. 8 caracteres)",
    "Password changed": "Contrasinal cambiado",
    "Gruvbox soft": "Gruvbox suave",
    "Default": "Predeterminado",
    "Default theme": "Tema predeterminado",
    "Light theme": "Tema claro",
    "Dark theme": "Tema escuro",
    "Midnight violet": "Violeta medianoite",
    "Light": "Claro",
    "Gruvbox hard": "Gruvbox duro",
    "Gruvbox light": "Gruvbox claro",
    "Nord": "Nord",
    "Dracula": "Dracula",
    "Solarized light": "Solarized claro",
    "Solarized dark": "Solarized escuro",
    "Catppuccin mocha": "Catppuccin mocha",
    "Monokai": "Monokai",
    "One Dark": "One Dark",
    "Everforest": "Everforest",
    "Everforest light": "Everforest claro",
    "Catppuccin latte": "Catppuccin latte",
    "Ayu dark": "Ayu escuro",
    "Ayu light": "Ayu claro",
    # edit profile
    "Applying…": "Aplicando…",
    "An image is still being applied.": "Aínda se está aplicando unha imaxe.",
    "Photo updated ✓": "Foto actualizada ✓",
    "Upload failed": "Fallou a subida",
    "No file selected": "Non se seleccionou ningún ficheiro",
    "Could not read that file": "Non se puido ler ese ficheiro",
    "Uploading…": "Subindo…",
    'Type "{username}" to confirm': 'Escribe "{username}" para confirmar',
    "Username does not match": "O nome de usuario non coincide",
    "Delete account?": "Eliminar a conta?",
    (
        "Your account, library, episode history, comments and follows will be deleted "
        "after a waiting period. Until it ends, you can cancel from your profile."
    ): (
        "A túa conta, a biblioteca, o historial de episodios, os comentarios e os seguimentos "
        "eliminaranse tras un período de espera. Ata que remate, podes cancelalo desde o teu perfil."
    ),
    "Delete forever": "Eliminar para sempre",
    "Profile saved": "Perfil gardado",
    "Your email changes to {email} once you enter the codes we sent.": (
        "O teu correo cambia a {email} cando introduzas os códigos que che enviamos."
    ),
    "Enter the code": "Introduce o código",
    "This account has an authenticator: enter its code too.": (
        "Esta conta ten un autenticador: introduce tamén o seu código."
    ),
    "Cancel the change": "Cancelar o cambio",
    "Email change cancelled": "Cambio de correo cancelado",
    "Your email change to {email} isn't confirmed yet. Until then you keep using your current one.": (
        "O cambio do teu correo a {email} aínda non está confirmado. Mentres tanto segues usando o actual."
    ),
    "Profile settings": "Configuración do perfil",
    "Save changes": "Gardar os cambios",
    "Delete account…": "Eliminar a conta…",
    # import
    "Import": "Importar",
    "Overall progress": "Progreso total",
    "Import failed: {error}": "Fallou a importación: {error}",
    "Import complete": "Importación completada",
    "{n} updated with new data": "{n} actualizados con novos datos",
    "1 updated with new data": "1 actualizado con novos datos",
    "{n} already in your library": "{n} xa na túa biblioteca",
    "Go to library": "Ir á biblioteca",
    "Matching shows": "Emparellando series",
    "Importing episode history": "Importando o historial de episodios",
    "Matching movies": "Emparellando filmes",
    "Importing comments": "Importando comentarios",
    "Importing rewatches": "Importando repeticións",
    "Couldn't match ({n})": "Non se puideron emparellar ({n})",
    "These may not be in the catalog yet, or the title didn't match closely enough. Try re-running the import later.": (
        "Pode que aínda non estean no catálogo, ou que o título non coincidise o suficiente. "
        "Proba a repetir a importación máis tarde."
    ),
    # export
    "Export your data": "Exportar os teus datos",
    "Download everything Renar stores about your account": "Descarga todo o que Renar garda da túa conta",
    "Request export": "Solicitar exportación",
    "Download": "Descargar",
    "Queued…": "En espera…",
    "Preparing your export…": "Preparando a túa exportación…",
    "Your export is ready.": "A túa exportación está lista.",
    "Export failed: {error}": "Fallou a exportación: {error}",
    "Requesting…": "Solicitando…",
    "Could not save the file": "Non se puido gardar o ficheiro",
    "Request a new export": "Solicitar nova exportación",
    "Retry export": "Tentar exportar de novo",
    "A full copy of everything Renar knows about your account, ready to download.": (
        "Unha copia completa de todo o que Renar sabe da túa conta, lista para descargar."
    ),
    (
        "Available to every account. A fresh export can be requested every 7 days "
        "(1 day for premium). Premium never changes whether you can export, only how "
        "often and how quickly."
    ): (
        "Dispoñible para todas as contas. Pódese solicitar unha exportación nova cada 7 días "
        "(1 día para premium). Premium nunca cambia se podes exportar, só a frecuencia e a rapidez."
    ),
    # import (unified: backend auto-detects the origin)
    "Restore a Renar export, or migrate from TV Time": "Restaura unha exportación de Renar ou migra desde TV Time",
    "Choose export file": "Escolle o ficheiro de exportación",
    "Restoring profile settings": "Restaurando a configuración do perfil",
    "Importing library": "Importando a biblioteca",
    "Restoring follows": "Restaurando os seguidos",
    "Library entries added": "Elementos engadidos á biblioteca",
    "Episodes recorded": "Episodios rexistrados",
    "Comments imported": "Comentarios importados",
    "Shows matched": "Series atopadas",
    "Movies matched": "Filmes atopados",
    "Rewatches recorded": "Repeticións rexistradas",
    "Follows restored": "Seguidos restaurados",
    "Blocks restored": "Bloqueos restaurados",
    "{n} entries already in your library": "{n} xa estaban na túa biblioteca",
    "1 entry already in your library": "1 entrada xa estaba na túa biblioteca",
    "{n} follows already in place": "{n} seguidos xa estaban activos",
    "1 follow already in place": "1 seguido xa estaba activo",
    "{n} comments couldn't be reattached": "{n} comentarios non se puideron volver ligar",
    "1 comment couldn't be reattached": "1 comentario non se puido volver ligar",
    "Importing lists": "Importando as listas",
    "Importing reviews": "Importando as recensións",
    "Restoring pictures": "Restaurando as imaxes",
    "Lists restored": "Listas restauradas",
    "Reviews restored": "Recensións restauradas",
    "Pictures restored": "Imaxes restauradas",
    "{n} reviews couldn't be restored": "{n} recensións non se puideron restaurar",
    "1 review couldn't be restored": "1 recensión non se puido restaurar",
    "{n} pictures couldn't be restored": "{n} imaxes non se puideron restaurar",
    "1 picture couldn't be restored": "1 imaxe non se puido restaurar",
    "Source": "Orixe",
    "Choose a source above first": "Escolle primeiro unha orixe arriba",
    "{n} failed due to a server error, try re-running the import": (
        "{n} fallaron por un erro do servidor, proba a executar a importación de novo"
    ),
    (
        "Pick where your export is from below, then upload the file. Renar checks "
        "it matches before importing anything, so a wrong guess never overwrites "
        "your library."
    ): (
        "Indica a orixe da exportación abaixo e sobe o ficheiro. Renar compróbao antes de importar "
        "nada, así que unha elección incorrecta nunca sobrescribe a túa biblioteca."
    ),
    # premium
    "Premium": "Premium",
    "Verified": "Verificado",
    "Reviewer": "Recensionista",
    "First crew": "Primeira tripulación",
    "First crew: helped test Renar before its release": (
        "Primeira tripulación: axudou a probar Renar antes do lanzamento"
    ),
    "Yours for life": "Teu para sempre",
    "Active until {date}": "Activo ata {date}",
    "Not active": "Non activo",
    "Ask the server admin to activate premium on your account.": (
        "Pídelle á administración do servidor que active premium na túa conta."
    ),
    "Badge, colors and custom posters": "Insignia, cores e carteis personalizados",
    "Preview": "Vista previa",
    "Style": "Estilo",
    "Ring around your photo": "Anel arredor da túa foto",
    "Username color": "Cor do nome de usuario",
    "Verification": "Verificación",
    "Your account is verified": "A túa conta está verificada",
    "Verification request pending": "Solicitude de verificación pendente",
    "Withdraw request": "Retirar solicitude",
    "Request verification": "Solicitar verificación",
    "Verification is a Premium add-on for public figures: opt in and your badge upgrades from Premium to Verified.": (
        "A verificación é un complemento premium para figuras públicas: actívaa e a túa insignia "
        "pasa de premium a verificada."
    ),
    "Custom posters": "Carteis personalizados",
    "Changing posters is a premium feature.": "Cambiar os carteis é unha función premium.",
    "About premium": "Sobre premium",
    "Change poster": "Cambiar cartel",
    "Poster updated": "Cartel actualizado",
    "Official posters": "Carteis oficiais",
    "No alternate posters found": "Non se atoparon carteis alternativos",
    "Could not load posters": "Non se puideron cargar os carteis",
    "Upload image": "Subir imaxe",
    "Use default poster": "Usar o cartel predeterminado",
    "Custom backdrops": "Fondos personalizados",
    "Changing backdrops is a premium feature.": "Cambiar os fondos é unha función premium.",
    "Change backdrop": "Cambiar fondo",
    "Backdrop updated": "Fondo actualizado",
    "Official backdrops": "Fondos oficiais",
    "No alternate backdrops found": "Non se atoparon fondos alternativos",
    "Could not load backdrops": "Non se puideron cargar os fondos",
    "Use default backdrop": "Usar o fondo predeterminado",
    "Custom episode stills": "Imaxes de episodio personalizadas",
    "Changing episode stills is a premium feature.": "Cambiar as imaxes de episodio é unha función premium.",
    "Change episode still": "Cambiar imaxe do episodio",
    "Episode still updated": "Imaxe do episodio actualizada",
    "Official stills": "Imaxes oficiais",
    "No alternate stills found": "Non se atoparon imaxes alternativas",
    "Could not load stills": "Non se puideron cargar as imaxes",
    "Use default still": "Usar a imaxe predeterminada",
    "Background image": "Imaxe de fondo",
    "Upload an image to show behind your profile header.": (
        "Sobe unha imaxe para amosar detrás da cabeceira do teu perfil."
    ),
    "Upload background image": "Subir imaxe de fondo",
    "Remove background": "Eliminar fondo",
    # upcoming countdowns (past)
    "1 DAY AGO": "HAI 1 DÍA",
    "{n} DAYS AGO": "HAI {n} DÍAS",
    "{n} WK AGO": "HAI {n} SEM.",
    "{n} WKS AGO": "HAI {n} SEM.",
    "{n} MO AGO": "HAI {n} MES",
    "{n} MOS AGO": "HAI {n} MESES",
    "{n} YR AGO": "HAI {n} ANO",
    "{n} YRS AGO": "HAI {n} ANOS",
    "Today": "Hoxe",
    "Coming up": "Máis adiante",
    "Back to today": "Volver a hoxe",
    # ranking, ratings, genres, premium, avatar/background pickers
    "#{rank}": "#{rank}",
    "Avg {avg} · {count} rated": "Media {avg} · {count} valoradas",
    "By day of week": "Por día da semana",
    "Could not load ranking": "Non se puido cargar a clasificación",
    "Custom photo ring & username color": "Anel de foto e cor de nome personalizados",
    "Custom posters, backdrops & episode stills": "Carteis, fondos e imaxes de episodio personalizados",
    "Custom profile background image": "Imaxe de fondo de perfil personalizada",
    "Custom watch-status colors": "Cores personalizadas do estado de visionado",
    "Dislike": "Non me gusta",
    "Drag to choose what part is visible": "Arrastra para escoller a parte visible",
    "Extra app themes": "Temas adicionais da app",
    "Genres": "Xéneros",
    "Leaderboard rankings": "Táboas de clasificación",
    "More episode label formats": "Máis formatos de etiqueta de episodio",
    "No genres yet": "Aínda sen xéneros",
    "No ratings yet": "Aínda sen valoracións",
    "No shows watched yet": "Aínda non viches ningunha serie",
    "Position your photo": "Coloca a túa foto",
    "Premium badge next to your name": "Insignia premium xunto ao teu nome",
    "Premium unlocks your rank by total watch time": (
        "Premium desbloquea a túa clasificación por tempo total de visionado"
    ),
    "Priority access to free features": "Acceso prioritario ás funcións gratuítas",
    "Ranking": "Clasificación",
    "Rankings are a premium feature": "As clasificacións son unha función premium",
    "Rating distribution": "Distribución de valoracións",
    "Ratings": "Valoracións",
    "Remove dislike": "Quitar non me gusta",
    "Requires Premium": "Require Premium",
    "Tap to see what premium unlocks": "Toca para ver o que desbloquea premium",
    "Total rated": "Total valoradas",
    "Unlock more themes with Premium": "Desbloquea máis temas con Premium",
    "Verified badge for public figures": "Insignia verificada para figuras públicas",
    "What premium includes": "Que inclúe premium",
    "Your profile photo sits in the circle. Drag to choose what shows behind it": (
        "A túa foto de perfil está no círculo. Arrastra para escoller que se ve detrás"
    ),
    "of {total}": "de {total}",
    "of {total} · {standing}": "de {total} · {standing}",
    "#{rank} of {total}": "#{rank} de {total}",
    "#{rank} of {total} · {standing}": "#{rank} de {total} · {standing}",
    "top {pct}%": "o {pct}% superior",
    "bottom {pct}%": "o {pct}% inferior",
    "Premium unlocks your ranking": "Premium desbloquea a túa clasificación",
    "{week} eps · 7d · {streak}d streak": "{week} ep. · 7d · {streak}d de racha",
    # home
    "Home": "Inicio",
    "Continue-watching hero": "Tarxeta de continuar vendo",
    "Show a large featured card for your most recent watch at the top of Home.": (
        "Amosa unha tarxeta grande co último que viches na parte superior de Inicio."
    ),
    "Show original titles": "Amosar títulos orixinais",
    "Always show each title in its original language instead of yours.": (
        "Amosa sempre cada título no seu idioma orixinal en vez de no teu."
    ),
    "Open on Home": "Abrir en Inicio",
    "Launch into Home instead of Library.": "Iniciar en Inicio en vez de Biblioteca.",
    "CONTINUE": "CONTINUAR",
    "Mark next episode watched": "Marcar visto o seguinte episodio",
    "Mark as watched": "Marcar como vista",
    "ALSO IN PROGRESS": "TAMÉN EN CURSO",
    "Nothing in progress": "Nada en curso",
    "Pick something up on your library to see it here.": "Colle algo na túa biblioteca para velo aquí.",
    "See full library →": "Ver toda a biblioteca →",
    # home progress style
    "Home progress style": "Estilo de progreso de Inicio",
    "Colors & styles": "Cores e estilos",
    "Unlock custom colors with Premium": "Desbloquea cores personalizadas con Premium",
    "Choose how season and series progress show up on Home.": (
        "Escolle como se amosa o progreso de tempada e serie en Inicio."
    ),
    "Colors": "Cores",
    "Season progress color": "Cor do progreso de tempada",
    "Series progress color": "Cor do progreso de serie",
    "Custom colors are a Premium feature.": "As cores personalizadas son unha función premium.",
    "Unlock with Premium": "Desbloquear con Premium",
    "More Home progress styles & colors": "Máis estilos e cores de progreso en Inicio",
    "Unlock more styles with Premium": "Desbloquea máis estilos con Premium",
    "Set as default": "Establecer como predeterminado",
    "Apply this hex color": "Aplicar esta cor hex",
    # episode label style
    "Episode label": "Etiqueta de episodio",
    "Choose how season and episode numbers show up next to episode titles.": (
        "Escolle como se amosan os números de tempada e episodio xunto ao título dos episodios."
    ),
    # library updates
    "Remove": "Eliminar",
    'Remove "{title}"?': 'Eliminar "{title}"?',
    "This will also erase its logged progress and rating. It can't be undone.": (
        "Isto tamén eliminará o progreso e a valoración rexistrados. Non se pode desfacer."
    ),
    "Mark as {status}": "Marcar como {status}",
    # library status colors
    "Status colors": "Cores de estado",
    "Choose an accent color for each status. It shows up as the badge bar on Library cards.": (
        "Escolle unha cor de acento para cada estado. Aparece como a barra de insignia nas tarxetas da Biblioteca."
    ),
    "Custom status colors are a Premium feature.": "As cores de estado personalizadas son unha función premium.",
    # appearance colors (pill colors tab)
    "Pill colors": "Cores da pílula",
    "Countdown pill": "Pílula da conta atrás",
    "Choose a color for each countdown tier on Upcoming: today/tomorrow, this week, later, and past.": (
        "Escolle unha cor para cada nivel da conta atrás en Próximos: hoxe/mañá, esta semana, máis adiante e pasado."
    ),
    "Today / tomorrow": "Hoxe / mañá",
    "This week": "Esta semana",
    "Later": "Máis adiante",
    "Weeks out": "Semanas vindeiras",
    "Past": "Pasado",
    "A few days ago": "Hai uns días",
    # comments
    "Post": "Publicar",
    # welcome / onboarding
    "Welcome to Renar": "Benvido/a a Renar",
    "Your films, shows & books in one place. Here's a quick look at what's where.": (
        "Os teus filmes, series e libros nun só lugar. Aquí vai un repaso rápido a onde está cada cousa."
    ),
    (
        "Your continue-watching hub: pick up where you left off. The logo in the top-left corner (shown the same way "
        "on every other tab) always brings you back here."
    ): (
        "O teu punto de partida para seguir vendo: retoma onde o deixaches. O logotipo na esquina superior esquerda "
        "(o mesmo en todos os separadores) lévate sempre de volta aquí."
    ),
    "Everything you're watching, watched, or plan to watch. Add titles and track progress season by season.": (
        "Todo o que estás a ver, viches ou planeas ver. "
        "Engade títulos e fai o seguimento do progreso tempada por tempada."
    ),
    "Discover new films and shows, browse by genre, and see what's trending.": (
        "Descobre novos filmes e series, navega por xéneros e mira o que está en tendencia."
    ),
    "New episodes and releases for the titles you follow, so you never miss a premiere.": (
        "Novos episodios e estreas dos títulos que segues, para que non perdas ningunha."
    ),
    "Your watch time, ratings, and genre breakdown: a look back at everything you've watched.": (
        "O teu tempo de visionado, as valoracións e a distribución por xéneros: un repaso a todo o que viches."
    ),
    "Profile & friends": "Perfil e amigos",
    "Customize your profile, follow friends, and see their activity from the Profile tab.": (
        "Personaliza o teu perfil, segue amigos e mira a súa actividade desde o separador de Perfil."
    ),
    "Get Started": "Comezar",
    "Next": "Seguinte",
    "Previous": "Anterior",
    "Skip": "Omitir",
    "Tap the highlighted logo above to continue": "Toca o logotipo destacado de arriba para continuar",
    "Tap the highlighted tab below to continue": "Toca o separador destacado de abaixo para continuar",
    # episode
    "No more episodes": "Sen máis episodios",
    # about
    "About Renar": "Sobre Renar",
    "The name, the mark and the palette": "O nome, a marca e a paleta",
    "The journey, and the vessel that holds it.": "A viaxe, e o recipiente que a contén.",
    "The name": "O nome",
    'Where "Renar" comes from, and how it\'s said.': 'De onde vén "Renar", e como se pronuncia.',
    "The mark & the palette": "A marca e a paleta",
    "Legal": "Legal",
    "Data sources, privacy policy and terms": "Fontes de datos, política de privacidade e termos",
    "Content data": "Datos de contido",
    "Where Renar's film, TV and book data comes from.": "De onde veñen os datos de filmes, series e libros de Renar.",
    "Renar uses The Movie Database (TMDB) to fetch posters, titles, and episode data.": (
        "Renar usa The Movie Database (TMDB) para obter carteis, títulos e datos de episodios."
    ),
    "TheTVDB is used as a fallback when TMDB has no match for a title.": (
        "TheTVDB úsase como alternativa cando TMDB non atopa coincidencia para un título."
    ),
    "Policies": "Políticas",
    "Where to find our legal documents.": "Onde atopar os nosos documentos legais.",
    "Privacy Policy": "Política de privacidade",
    "Terms of Service": "Termos do servizo",
    "I'm 14 or older and I accept the {terms} and the {privacy}": (
        "Teño 14 anos ou máis e acepto os {terms} e a {privacy}"
    ),
    "Tick the box to accept the Terms and confirm your age": (
        "Marca a caixa para aceptar os Termos e confirmar a túa idade"
    ),
    "Etymology": "Etimoloxía",
    "The spiral's meaning, and the colors it's drawn in.": (
        "O significado da espiral, e as cores coas que está debuxada."
    ),
    ('"Renar" is built from ren (journey, the course of a life) and -ar (vessel, the thing that holds and endures).'): (
        '"Renar" fórmase a partir de ren (viaxe, o curso dunha vida) e -ar (recipiente, aquilo que contén e perdura).'
    ),
    "ren: journey": "ren: viaxe",
    (
        "From a root for flowing and running its course, the same one behind old Celtic river names such as "
        "the Rhine (Gaulish Rēnos): a life, like a current, moves on and doesn't repeat itself."
    ): (
        "Dunha raíz que significa fluír e seguir o seu curso, a mesma dos vellos nomes celtas de ríos coma "
        "o Rin (en galo, Rēnos): unha vida, coma unha corrente, avanza e non se repite."
    ),
    "-ar: vessel": "-ar: recipiente",
    (
        'A Latin suffix still alive in Galician, the one in pomar (orchard, "place of apples") and fogar '
        '(hearth, "place of fire"): a small ending that turns a thing into the place where it gathers and '
        "stays."
    ): (
        'Un sufixo latino aínda vivo no galego, o de pomar ("lugar de mazás") e fogar ("lugar do lume"): '
        "unha pequena terminación que converte unha cousa no lugar onde se reúne e permanece."
    ),
    "Pronunciation": "Pronuncia",
    "REN-ar, /ˈre.nar/, with a rolled r, as in Galician.": "REN-ar, /ˈre.nar/, cun erre forte, coma en galego.",
    (
        "It names two things at once: the journey itself, the continuous thread of a life, with every book, film, "
        "city and encounter along it; and the vessel that keeps it, the record without which the journey would leave "
        "no trace."
    ): (
        "Nomea dúas cousas á vez: a propia viaxe, o fío continuo dunha vida, con cada libro, filme, cidade e "
        "encontro no seu percorrido; e o recipiente que a garda, o rexistro sen o cal a viaxe non deixaría rastro."
    ),
    (
        "Renar isn't an attested historical word. It's built to sound like one, inspired by the phonology of ancient "
        "Gallaecian and Proto-Celtic, the same way many enduring names are: a coherent invented history, not a claim "
        "to authenticity."
    ): (
        "Renar non é unha palabra historicamente atestada. Está construída para soar como se o fose, inspirada na "
        "fonoloxía do galaico antigo e do protocelta, do mesmo xeito que moitos nomes perdurables: unha historia "
        "inventada coherente, non unha reivindicación de autenticidade."
    ),
    "The mark": "A marca",
    (
        "Every life shares the same few things: a point where it starts, a line, and two rings around them. "
        "Everything else is personal: where the point sits, how big the circle is, how far apart the rings "
        "are, how thick the line runs and which way it goes. This mark is one life drawn that way."
    ): (
        "Toda vida comparte as mesmas poucas cousas: un punto onde comeza, unha liña e dous aneis arredor. "
        "Todo o demais é persoal: onde está o punto, o tamaño do círculo, a distancia entre os aneis, o "
        "groso da liña e o camiño que colle. Esta marca é unha vida debuxada así."
    ),
    "The point: the start": "O punto: o comezo",
    (
        "You, at birth. It's also the vessel: it goes with you and carries your record, whether that's an "
        "app, a diary or only memory. It can sit at the centre or nearer one edge, so some roads ahead are "
        "longer than others."
    ): (
        "Ti, ao nacer. Tamén é o recipiente: vai contigo e garda o teu rexistro, xa sexa unha app, un "
        "diario ou só a memoria. Pode estar no centro ou máis preto dun bordo, así que algúns camiños por "
        "diante son máis longos ca outros."
    ),
    "The line: ren": "A liña: ren",
    (
        "Your life. It thins as it goes, like a crayon wearing down, because time is being spent; how thick "
        "it starts and how fast it thins differ for everyone. Some lines run straight from start to end; "
        "others loop and spiral, living more in the same time. The finished line is the renar: the log of a "
        "life."
    ): (
        "A túa vida. Vaise adelgazando, coma un lapis de cera que se gasta, porque o tempo se vai gastando; o groso "
        "co que comeza e o que tarda en adelgazar son distintos para cada quen. Unhas liñas van dereitas do comezo "
        "ao final; outras dan voltas en espiral e viven máis no mesmo tempo. A liña rematada é o renar: o rexistro "
        "dunha vida."
    ),
    "The rings: the end": "Os aneis: o final",
    (
        "Reaching the inner ring is when the end is marked. The gap after it is extra time, like stoppage "
        "time in a match: some lives end right at the first ring, others get a few more minutes, but every "
        "line ends before the second. Past it lies the otherworld."
    ): (
        "Chegar ao anel de dentro é cando o final queda marcado. O oco que vén despois é tempo extra, coma "
        "o desconto nun partido: unhas vidas rematan xusto no primeiro anel, outras gañan uns minutos máis, "
        "pero toda liña remata antes do segundo. Máis alá está o Outro Mundo."
    ),
    (
        "The spiral and its ring take their shape from the cup-and-ring carvings "
        "left across Atlantic Galicia in the Bronze Age, and from the old "
        "tradition of giving a seal or coin die a fixed boundary to live inside."
    ): (
        "A espiral e o seu anel toman a súa forma dos petróglifos de coviñas e aneis deixados pola Galicia atlántica "
        "na Idade do Bronce, e da vella tradición de dar a un selo ou cuño de moeda un límite fixo no que vivir."
    ),
    (
        "The rings are the threshold of the otherworld of Celtic and Galician lore, which the dead reach by "
        "a crossing, much as Charon ferried them in Greek myth. Galicia still says that whoever doesn't go "
        "to San Andrés de Teixido alive goes there dead."
    ): (
        "Os aneis son o limiar do Outro Mundo da tradición celta e galega, ao que os mortos chegan por unha "
        "travesía, coma na barca de Caronte do mito grego. En Galicia aínda se di que a San Andrés de "
        "Teixido vai de morto quen non foi de vivo."
    ),
    "The palette": "A paleta",
    (
        "Granite and weathered bronze rather than terracotta and cream: colors worn by permanence, not warmed by "
        "nostalgia."
    ): (
        "Granito e bronce envellecido en vez de terracota e crema: cores desgastadas pola permanencia, non quentadas "
        "pola nostalxia."
    ),
    "Slate ink": "Tinta de lousa",
    "The mark and the type.": "A marca e o tipo de letra.",
    "Patina": "Pátina",
    "The single accent color, used once per view.": "A única cor de acento, usada unha vez por pantalla.",
    "Bronze": "Bronce",
    "Reserved for the point where the line starts.": "Reservada para o punto onde comeza a liña.",
    "Stone": "Pedra",
    "The ground the mark rests on.": "O fondo sobre o que repousa a marca.",
    "On dark": "Sobre escuro",
    "On light": "Sobre claro",
    "Loading more…": "Cargando máis…",
    "End of the list": "Fin da lista",
    # custom themes
    "Custom themes": "Temas personalizados",
    "Build your own theme with Premium": "Crea o teu propio tema con Premium",
    "New custom theme": "Novo tema personalizado",
    "New theme": "Novo tema",
    "No custom themes yet.": "Aínda non tes temas personalizados.",
    "Building new custom themes is a Premium feature. Existing ones still apply.": (
        "Crear novos temas personalizados é unha función Premium. Os xa creados séguense aplicando."
    ),
    "Apply": "Aplicar",
    'Using "{label}"': 'Usando "{label}"',
    "Switch back": "Volver ao anterior",
    "Share": "Compartir",
    "Share season": "Compartir tempada",
    'Share "{label}"': 'Compartir "{label}"',
    "Anyone can import this code to get an identical theme.": (
        "Calquera pode importar este código para obter un tema idéntico."
    ),
    "Copy code": "Copiar código",
    "Copied to clipboard": "Copiado ao portapapeis",
    "Download .json": "Descargar .json",
    "Delete this theme?": "Eliminar este tema?",
    "Could not delete this theme": "Non se puido eliminar este tema",
    "Could not import this theme": "Non se puido importar este tema",
    "Could not save this theme": "Non se puido gardar este tema",
    "Could not switch back": "Non se puido volver ao tema anterior",
    "Import a theme": "Importar un tema",
    "Paste a theme code": "Pega un código de tema",
    "Import code": "Importar código",
    "Pick .json file": "Escoller ficheiro .json",
    "or": "ou",
    "Paste from clipboard": "Pegar do portapapeis",
    "Paste a code someone shared with you, or pick an exported .json file.": (
        "Pega un código que alguén che compartiu, ou escolle un ficheiro .json exportado."
    ),
    "Ready to import": "Listo para importar",
    "Untitled theme": "Tema sen nome",
    "That doesn't look like a valid theme code": "Iso non parece un código de tema válido",
    "That doesn't look like a valid theme file": "Iso non parece un ficheiro de tema válido",
    "Theme imported": "Tema importado",
    "Theme saved": "Tema gardado",
    "Could not apply this theme": "Non se puido aplicar este tema",
    "Saved, but could not refresh the live theme": "Gardado, pero non se puido actualizar o tema activo",
    "Name": "Nome",
    "Dark": "Escuro",
    "Fix the seed color first": "Corrixe primeiro a cor base",
    "Left unset, an accent falls back to the default theme's.": (
        "Se non se define, un acento usa o do tema predeterminado."
    ),
    "Primary": "Primaria",
    "Secondary": "Secundaria",
    "Tertiary": "Terciaria",
    "Error": "Erro",
    "Theme colors (optional)": "Cores do tema (opcional)",
    "Left unset, these come from the base color automatically.": (
        "Se non se definen, derívanse automaticamente da cor base."
    ),
    "Sample text on this theme.": "Texto de exemplo neste tema.",
    "Save theme": "Gardar tema",
    "Required": "Obrigatorio",
    "Building custom themes is a Premium feature.": "Crear temas personalizados é unha función Premium.",
    "Or enter a custom hex color": "Ou introduce unha cor hexadecimal personalizada",
    "Edit theme": "Editar tema",
    "Base color": "Cor base",
    "Sets the whole look: every other color in the app is derived from this one.": (
        "Define todo o aspecto: o resto das cores da app derívanse desta."
    ),
    "More colors": "Máis cores",
    "Quick picks": "Escolla rápida",
    "Fine-tune colors (optional)": "Axustar cores (opcional)",
    "Medals & stats": "Medallas e estatísticas",
    "Stats highlight": "Destaque de estatísticas",
    "Library status colors": "Cores de estado da Biblioteca",
    "Clear": "Limpar",
    "Must be 6 hex digits": "Deben ser 6 díxitos hexadecimais",
    # share
    "Could not create share image": "Non se puido crear a imaxe para compartir",
    "Copied share image to clipboard": "Imaxe para compartir copiada",
    "Sharing images isn't supported on this device": "Compartir imaxes non está dispoñible neste dispositivo",
    "Film": "Filme",
    "TV Show": "Serie",
    # per-rewatch rating history dialog
    "Rating history": "Historial de valoracións",
    "Unrated": "Sen valorar",
    "Could not load rating history": "Non se puido cargar o historial de valoracións",
    "Could not save rating. Please try again.": "Non se puido gardar a valoración. Téntao de novo.",
    "Something went wrong": "Algo saíu mal",
    "The server is busy, please try again": "O servidor está ocupado, téntao de novo",
    "Your session has ended. Please try again.": "A túa sesión rematou. Téntao de novo.",
    "{version} · build {build} · {channel}": "{version} · compilación {build} · {channel}",
    "The server returned an error (HTTP {status}). Please try again.": (
        "O servidor devolveu un erro (HTTP {status}). Téntao de novo."
    ),
    "Connection lost, retrying…": "Conexión perdida, tentándoo de novo…",
    "Could not load seasons {seasons} to check earlier episodes. Try again.": (
        "Non se puideron cargar as tempadas {seasons} para revisar os episodios anteriores. Téntao de novo."
    ),
    "This item couldn't be shown": "Este elemento non se puido amosar",
    "Couldn't load more. Tap to retry": "Non se puido cargar máis. Toca para tentalo de novo",
    # Profile → About: build, licenses and links
    "Made by Breren": "Feito por Breren",
    "Third-party licenses": "Licenzas de terceiros",
    "Report a problem": "Informar dun problema",
    "Every package in the app, with its license": "Cada paquete da app coa súa licenza",
    "License": "Licenza",
    "App code (Python)": "Código da app (Python)",
    "Engine and plugins (Flutter/Dart)": "Motor e complementos (Flutter/Dart)",
    "Could not load the license text.": "Non se puido cargar o texto da licenza.",
    "Unknown": "Descoñecida",
    "Sideloaded APK": "APK instalado a man",
    "Google Play": "Google Play",
    "Web": "Web",
    "Built from source": "Compilado desde o código",
    # when something was watched (item 52)
    "Watched {moment}": "Visto o {moment}",
    "Add the date you watched it": "Engade a data na que o viches",
    "Change the date": "Cambiar a data",
    "That moment hasn't come yet": "Ese momento aínda non chegou",
    "Could not change the date. Please try again.": "Non se puido cambiar a data. Téntao de novo.",
    # where something was watched (item 53)
    "Where?": "Onde?",
    "Cinema": "Cine",
    "TV": "TV",
    "Disc": "Disco",
    "File": "Ficheiro",
    "Other": "Outro",
    "Streaming": "Streaming",
    "Where you watched it": "Onde o viches",
    "Screen": "Pantalla",
    "Platform": "Plataforma",
    "Computer": "Computador",
    "Tablet": "Tableta",
    "Phone": "Móbil",
    "Pirated": "Pirata",
    "TV channel": "Canle de TV",
    "Search platforms": "Buscar plataformas",
    "1 vote": "1 voto",
    "{count} votes": "{count} votos",
    "Could not load the services": "Non se puideron cargar os servizos",
    "Could not save where you watched it. Please try again.": "Non se puido gardar onde o viches. Téntao de novo.",
    # error details the server sends (i18n/server_details.py)
    "That file is too large to import.": "O ficheiro é demasiado grande para importalo.",
    "Another import is still running. Try again when it has finished.": (
        "Aínda hai unha importación en curso. Téntao de novo cando remate."
    ),
    "There is no rewatch to undo.": "Non hai ningunha repetición que desfacer.",
    "Films and books have no seasons or episodes.": "Os filmes e os libros non teñen tempadas nin episodios.",
    "This title is already in your library. Refresh and try again.": (
        "Este título xa está na túa biblioteca. Actualiza e téntao de novo."
    ),
    "This file is damaged and can't be read.": "Este ficheiro está danado e non se pode ler.",
    "This file is damaged: it holds the same file twice.": (
        "Este ficheiro está danado: contén dúas veces o mesmo ficheiro."
    ),
    (
        "You already have {title} in your library under that catalog match. Remove one of the two "
        "duplicate entries instead."
    ): (
        "Xa tes {title} na túa biblioteca con esa coincidencia do catálogo. Elimina unha das dúas entradas duplicadas."
    ),
    "That was deleted meanwhile.": "Iso eliminouse entretanto.",
    "Temporary server error, please retry": ("Erro temporal do servidor. Téntao de novo."),
    "A value in the request is out of range or otherwise unstorable for its field": (
        "Un valor da petición está fóra do intervalo ou non se pode gardar no seu campo."
    ),
    "`from` must not be after `to`": "`from` non pode ser posterior a `to`",
    "A show needs a season and an episode": "Unha serie precisa dunha tempada e dun episodio",
    "Admin panel not configured: grant an account a role with `uv run admin-grant <username> admin`": (
        "O panel de administración non está configurado: dálle un rol a unha conta con "
        "`uv run admin-grant <username> admin`"
    ),
    "Already verified": "Xa está verificada",
    "An export is already in progress": "Xa hai unha exportación en curso",
    "Could not read that image file": "Non se puido ler ese ficheiro de imaxe",
    "Current password is incorrect": "O contrasinal actual non é correcto",
    "Email already confirmed": "O correo xa está confirmado",
    "Your email is already confirmed. Change it from your profile": (
        "O correo xa está confirmado. Cámbiao desde o teu perfil"
    ),
    "Email already taken": "Ese correo xa está en uso",
    "Entry is already linked to a catalog title": "A entrada xa está ligada a un título do catálogo",
    "That file is too large (over {mb} MB)": "O ficheiro é demasiado grande (máis de {mb} MB)",
    "Incorrect username or password": "Nome de usuario ou contrasinal incorrectos",
    "Invalid admin API token": "O token da API de administración non é válido",
    "Invalid or expired token": "Token non válido ou caducado",
    "item_ids must contain every item in this list exactly once": (
        "item_ids debe conter cada elemento desta lista unha soa vez"
    ),
    "Mark this episode watched before rewatching it": "Marca este episodio como visto antes de repetilo",
    "Mark this title as finished before rewatching it": "Marca este título como rematado antes de repetilo",
    "No export ready for this account": "Non hai ningunha exportación lista para esta conta",
    "No ranking metrics configured": "Non hai medidas de clasificación configuradas",
    "Not authenticated": "Non iniciaches sesión",
    "Not found": "Non se atopou",
    "Not on the reviewer whitelist": "Non estás na lista de recensionistas",
    "Only a TV show has episodes": "Só as series teñen episodios",
    "Only a TV show has seasons": "Só as series teñen tempadas",
    "Parent comment is not in this thread": "O comentario ao que respondes non está neste fío",
    "Parent comment not found": "Non se atopou o comentario ao que respondes",
    "Premium required for background image": "Precisas Premium para a imaxe de fondo",
    "Premium subscription required": "Precisas unha subscrición Premium",
    "Profile style is currently disabled": "O estilo do perfil está desactivado agora mesmo",
    "Ranking is currently disabled": "A clasificación está desactivada agora mesmo",
    "This premium feature is currently disabled": "Esta función premium está desactivada agora mesmo",
    "Reply nesting limit reached": "Chegaches ao límite de respostas aniñadas",
    "Request body too large": "A petición é demasiado grande",
    "Rewatch event not found": "Non se atopou a repetición",
    "season and episode must be given together": "A tempada e o episodio deben ir xuntos",
    "Session expired": "A sesión caducou",
    "Session expired. Reload the register page": "A sesión caducou. Recarga a páxina de rexistro",
    "Streaming services are unavailable right now": "Os servizos de streaming non están dispoñibles agora mesmo",
    "That image is too large": "Esa imaxe é demasiado grande",
    "That title was just linked by another request. Refresh and try again": (
        "Outra petición acaba de ligar ese título. Recarga e téntao de novo"
    ),
    "This account has been banned": "Esta conta foi expulsada",
    "This account is suspended": "Esta conta está suspendida",
    "Title already in this list": "O título xa está nesta lista",
    "Too many failed sign-in attempts. Please try again later.": (
        "Demasiados intentos de inicio de sesión fallidos. Téntao máis tarde."
    ),
    "Too many imports running right now. Please try again shortly.": (
        "Hai demasiadas importacións en curso agora mesmo. Téntao de novo en breve."
    ),
    "The import could not be started. Please try again shortly.": (
        "Non se puido iniciar a importación. Téntao de novo en breve."
    ),
    "Too many new images": "Demasiadas imaxes novas",
    "No book with that ISBN": "Non hai ningún libro con ese ISBN",
    "That edition belongs to another book": "Esa edición pertence a outro libro",
    "Not a valid ISBN": "Non é un ISBN válido",
    "Too many open event streams": "Hai demasiadas conexións de eventos abertas",
    "Too many resend requests. Please wait before trying again.": (
        "Demasiadas peticións de reenvío. Agarda antes de tentalo de novo."
    ),
    "Turnstile is not configured": "Turnstile non está configurado",
    "Unknown confirmation purpose": "Motivo de confirmación descoñecido",
    "Unrecognized export file": "Non se recoñece o ficheiro de exportación",
    "User not found": "Non se atopou o usuario",
    "Username already taken": "Ese nome de usuario xa está en uso",
    "Checking…": "Comprobando…",
    "Available": "Dispoñible",
    "Taken": "Xa está en uso",
    "Username must not contain @": "O nome de usuario non pode levar @",
    "Username must not contain invisible or control characters": (
        "O nome de usuario non pode levar caracteres invisibles nin de control"
    ),
    "Username must not mix alphabets, such as Latin with Cyrillic or Greek": (
        "O nome de usuario non pode mesturar alfabetos, como o latino co cirílico ou o grego"
    ),
    "Verification requests are currently disabled": "As solicitudes de verificación están desactivadas agora mesmo",
    "Watch every aired episode of this season before rating it": (
        "Mira todos os episodios emitidos desta tempada antes de valorala"
    ),
    "You already reviewed this title. Edit your existing review instead": (
        "Xa fixeches unha recensión deste título. Edita a que xa tes"
    ),
    "You already saved this title": "Xa gardaches este título",
    "You can't block yourself": "Non te podes bloquear a ti mesmo",
    "You can't report your own comment": "Non podes denunciar o teu propio comentario",
    "You can't report your own review": "Non podes denunciar a túa propia recensión",
    "You can't report yourself": "Non te podes denunciar a ti mesmo",
    "You cannot follow yourself": "Non te podes seguir a ti mesmo",
    "e.g. https://api.example.org": "p. ex. https://api.example.org",
    "Use an https:// address": "Usa un enderezo https://",
    "An older copy of Renar is installed in {folder}.": "Hai unha copia máis antiga de Renar instalada en {folder}.",
    "Remove the old copy": "Retirar a copia antiga",
    "The old copy in {folder} was removed.": "Retirouse a copia antiga en {folder}.",
    "No permission to remove the old copy, so nothing changed.": (
        "Non tes permiso para retirar a copia antiga, así que non cambiou nada."
    ),
    "The old copy's uninstaller stopped, so it wasn't removed.": (
        "O desinstalador da copia antiga parou, así que non se retirou."
    ),
    "The old copy is already gone.": "A copia antiga xa non está.",
    "Couldn't start the old copy's uninstaller, so nothing changed.": (
        "Non se puido iniciar o desinstalador da copia antiga, así que non cambiou nada."
    ),
    "Renar {version} was not installed": "Non se instalou Renar {version}",
    "The update wasn't installed, so Renar is unchanged. Get the new version from the releases page.": (
        "A actualización non se instalou, así que Renar non cambiou. Obtén a nova versión na páxina de versións."
    ),
    "Releases": "Versións",
    # TODO 78: renar-backend's catalog, title and export texts
    "The book catalog is unavailable": "O catálogo de libros non está dispoñible",
    "The film catalog is unavailable": "O catálogo de filmes e series non está dispoñible",
    "The film catalog is not configured": "O catálogo de filmes e series non está configurado",
    "The image catalog is unavailable": "O catálogo de imaxes non está dispoñible",
    "Adaptations are unavailable right now": "As adaptacións non están dispoñibles agora",
    "Not a catalog picture": "Non é unha imaxe do catálogo",
    "That title is not a catalog match for this entry": "Ese título non coincide co catálogo para esta entrada",
    "Only a book has editions": "Só un libro ten edicións",
    "Only a series has seasons": "Só unha serie ten tempadas",
    "Only a series has stills": "Só unha serie ten imaxes de episodio",
    "A book has no credits": "Un libro non ten créditos",
    "That title is of another media type": "Ese título é doutro tipo de medio",
    "Provide title_id, or media_type and title": (
        "Indica un título ou o seu identificador, ou o tipo de medio e o título"
    ),
    "This export is from an older version of Renar and can't be imported": (
        "Esta exportación é dunha versión anterior de Renar e non se pode importar"
    ),
    # server answers, and singular forms of counted lines
    "You must accept the Terms of Service": "Tes que aceptar os Termos do servizo",
    "We couldn't verify that you're human. Please try again": "Non se puido verificar que es humano. Téntao de novo",
    "An invite code is required to register": "Precisas un código de convite para rexistrarte",
    "Invalid invite code": "O código de convite non é válido",
    "Invite code has expired": "O código de convite caducou",
    "Invite code has been fully used": "O código de convite xa se usou todas as veces",
    "Username or email already taken": "Ese nome de usuario ou correo xa está en uso",
    "No confirmation is pending": "Non hai ningunha confirmación pendente",
    "That code has expired. Request a new one": "O código caducou. Pide un novo",
    "Too many attempts. Request a new code": "Demasiados intentos. Pide un código novo",
    "Incorrect code": "Código incorrecto",
    "Premium required for this theme": "Precisas Premium para este tema",
    "Premium required for this progress style": "Precisas Premium para este estilo de progreso",
    "Premium required for this episode label style": "Precisas Premium para este estilo de etiqueta de episodio",
    "A book has no seasons": "Un libro non ten tempadas",
    "A book has no artwork": "Un libro non ten imaxes",
    "A book has no stills": "Un libro non ten imaxes de episodio",
    "That date is before 1900": "Esa data é anterior a 1900",
    "That date is in the future": "Esa data está no futuro",
    "A rewatch can't be before the first watch": "Unha repetición non pode ser anterior ao primeiro visionado",
    "The first watch can't be after a rewatch": "O primeiro visionado non pode ser posterior a unha repetición",
    "Too many requests. Please wait a moment and try again.": (
        "Demasiadas peticións. Agarda un momento e téntao de novo."
    ),
    "A list holds at most {max} titles": "Unha lista ten como moito {max} títulos",
    "S{season}E{episode} has not aired yet (air date: {date})": (
        "T{season}E{episode} aínda non se emitiu (data de emisión: {date})"
    ),
    "You already have a ready export. You can request a new one later.": (
        "Xa tes unha exportación lista. Podes solicitar outra máis tarde."
    ),
    "This looks like a {found} export, not {claimed}.": "Isto parece unha exportación de {found}, non de {claimed}.",
    "This account will be permanently deleted in 1 day.": "Esta conta eliminarase definitivamente nun día.",
    "Camera access was refused. Allow it in the system settings, or type the ISBN.": (
        "Negouse o acceso á cámara. Permíteo na configuración do sistema ou escribe o ISBN."
    ),
    "Books, their editions and covers come from Open Library, run by the Internet Archive.": (
        "Os libros, as súas edicións e as portadas veñen de Open Library, do Internet Archive."
    ),
    "Which films and series are based on which books comes from Wikidata.": (
        "Que filmes e series se basean en que libros vén de Wikidata."
    ),
    "ren: journey · -ar: vessel": "ren: viaxe · -ar: recipiente",
    "Could not refresh the list": "Non se puido actualizar a lista",
    "The password must have at least {n} characters": "O contrasinal debe ter polo menos {n} caracteres",
    "That password is too long": "Ese contrasinal é demasiado longo",
    "The username must have at least {n} characters": "O nome de usuario debe ter polo menos {n} caracteres",
    "The username must have at most {n} characters": "O nome de usuario pode ter como moito {n} caracteres",
    "Notes can have at most {n} characters": "As notas poden ter como moito {n} caracteres",
    "That e-mail address is not valid": "Ese enderezo de correo non é válido",
    "Could not unmark season(s) {seasons}. Please try again": (
        "Non se puideron desmarcar as tempadas {seasons}. Téntao de novo"
    ),
    # why an import is refused or stopped
    "This file has too many titles to import: 100,000 is the most.": (
        "Este ficheiro ten demasiados títulos para importalo: o máximo son 100.000."
    ),
    "This file has too many comments to import: 20,000 is the most.": (
        "Este ficheiro ten demasiados comentarios para importalo: o máximo son 20.000."
    ),
    "The import took too long and was stopped. What it had imported by then is kept.": (
        "A importación tardou demasiado e detívose. O que xa se importara consérvase."
    ),
    "The upload took too long. Please try again on a faster connection.": (
        "A subida tardou demasiado. Téntao de novo cunha conexión máis rápida."
    ),
    "This account no longer exists.": "Esta conta xa non existe.",
    "The server restarted during the import. Please start it again.": (
        "O servidor reiniciouse durante a importación. Volve comezala."
    ),
}

PT = {
    "That file is empty": "Esse ficheiro está vazio",
    "{eps}/{total} episode · {pct}%": "{eps}/{total} episódio · {pct}%",
    "That was the last episode known so far": "Esse era o último episódio conhecido até agora",
    # library
    "Refresh": "Recarregar",
    # days of the week
    "Monday": "segunda-feira",
    "Tuesday": "terça-feira",
    "Wednesday": "quarta-feira",
    "Thursday": "quinta-feira",
    "Friday": "sexta-feira",
    "Saturday": "sábado",
    "Sunday": "domingo",
    "Mon": "seg",
    "Tue": "ter",
    "Wed": "qua",
    "Thu": "qui",
    "Fri": "sex",
    "Sat": "sáb",
    "Sun": "dom",
    # lists and notifications
    "Delete all notifications?": "Eliminar todas as notificações?",
    "Move up": "Mover para cima",
    "Move down": "Mover para baixo",
    # comments and menus
    "Delete this comment?": "Eliminar este comentário?",
    "Delete your review?": "Eliminar a sua crítica?",
    "This can't be undone.": "Esta ação não pode ser desfeita.",
    "More options": "Mais opções",
    # stats
    "Total watch time": "Tempo total de visualização",
    # confirmations and title screen
    "Unmark the whole season?": "Desmarcar toda a temporada?",
    "Unmark the whole show?": "Desmarcar toda a série?",
    "Its episodes lose their watch dates, ratings and rewatches.": (
        "Os seus episódios perdem as datas de visualização, as classificações e as repetições."
    ),
    "Unmark": "Desmarcar",
    "{n} min": "{n} min",
    "~{n} min/ep": "~{n} min/ep.",
    # rewatch history
    "Remove this rewatch?": "Remover esta repetição?",
    # episode screen
    "Could not load what you have watched": "Não foi possível carregar o que já viu",
    # sign-up verification
    "Try again": "Tentar novamente",
    "The verification took too long": "A verificação demorou demasiado",
    # reviews
    "Could not load reviews": "Não foi possível carregar as críticas",
    "Edit review": "Editar crítica",
    "No reviews yet": "Ainda não há críticas",
    "Reviews": "Críticas",
    "Review": "Crítica",
    "Write a review": "Escrever uma crítica",
    "Write your review…": "Escreva a sua crítica…",
    # custom lists
    "1 title": "1 título",
    "Add to list": "Adicionar à lista",
    "Add to list…": "Adicionar à lista…",
    'Added to "{name}"': 'Adicionado a "{name}"',
    "Could not load list": "Não foi possível carregar a lista",
    "Could not load lists": "Não foi possível carregar as listas",
    "Delete list?": "Eliminar lista?",
    "List": "Lista",
    "My Lists": "As minhas listas",
    "Name is required": "O nome é obrigatório",
    "New list": "Nova lista",
    "New list…": "Nova lista…",
    "No lists yet": "Ainda não há listas",
    "Rename": "Renomear",
    "Rename list": "Renomear lista",
    "This list is empty": "Esta lista está vazia",
    'This removes "{name}". The titles in it stay in your library.': (
        'Isto remove "{name}". Os títulos da lista continuam na sua biblioteca.'
    ),
    "Your custom collections of titles": "As suas coleções personalizadas de títulos",
    "{n} titles": "{n} títulos",
    # navigation
    "Library": "Biblioteca",
    "Explore": "Explorar",
    "Upcoming": "Próximos",
    "Stats": "Estatísticas",
    "Profile": "Perfil",
    # auth
    "Username or email": "Nome de utilizador ou email",
    "Password": "Palavra-passe",
    "Server": "Servidor",
    "e.g. http://192.168.0.50:8000 from your phone": "p. ex. http://192.168.0.50:8000 a partir do telemóvel",
    "Fill in both fields": "Preencha ambos os campos",
    "Cannot reach {url}. Check the server address": (
        "Não foi possível ligar a {url}. Verifique o endereço do servidor"
    ),
    "Your films, shows & books in one place": "Os seus filmes, séries e livros num só lugar",
    "Log in": "Iniciar sessão",
    "No account? Register": "Não tem conta? Registe-se",
    "{n} more taps to reveal server settings": "Mais {n} toques para mostrar as definições do servidor",
    "{n} more tap to reveal server settings": "Mais {n} toque para mostrar as definições do servidor",
    "{n} more taps to hide server settings": "Mais {n} toques para ocultar as definições do servidor",
    "{n} more tap to hide server settings": "Mais {n} toque para ocultar as definições do servidor",
    "Username": "Nome de utilizador",
    "Email": "Email",
    "Password (min 8 chars)": "Palavra-passe (mín. 8 caracteres)",
    "Invite code": "Código de convite",
    "Registration is currently closed": "O registo está atualmente encerrado",
    "Fill in all fields": "Preencha todos os campos",
    "Verifying you're human…": "A verificar que não é um robô…",
    "Verified: you're human": "Verificado: não é um robô",
    "Open verification": "Abrir verificação",
    "Complete verification in the browser tab that just opened": (
        "Conclua a verificação no separador do navegador que acabou de abrir"
    ),
    "Success!": "Concluído!",
    "Verification not complete. Try again": "Verificação incompleta. Tente novamente",
    "Cannot reach server. Is the backend running?": ("Não foi possível ligar ao servidor. O backend está em execução?"),
    "Too many attempts. Please wait a moment and try again": (
        "Demasiadas tentativas. Aguarde um momento e tente novamente"
    ),
    "Access blocked. Contact support if this persists": "Acesso bloqueado. Contacte o suporte se isto persistir",
    "Create account": "Criar conta",
    "Register": "Registar",
    "Back to login": "Voltar ao início de sessão",
    "Wrong authenticator code": "Código do autenticador incorreto",
    "An authenticator is already on for this account": "Esta conta já tem um autenticador ativo",
    "Start the authenticator set-up again": "Comece de novo a configuração do autenticador",
    "An account with a role must keep its authenticator": "Uma conta com uma função tem de manter o seu autenticador",
    "This account has no authenticator": "Esta conta não tem autenticador",
    "Recovery codes": "Códigos de recuperação",
    (
        "Each of these codes signs you in once if you lose your authenticator. Keep them somewhere safe: they are "
        "shown only now."
    ): (
        "Cada um destes códigos permite-lhe iniciar sessão uma vez se perder o autenticador. Guarde-os num "
        "lugar seguro: só são mostrados agora."
    ),
    "Copy": "Copiar",
    "I saved them": "Já os guardei",
    "Turn on": "Ativar",
    "Code": "Código",
    "Scan this QR code with your authenticator app, or type the key into it, then enter the 6-digit code it shows.": (
        "Leia este código QR com a sua app de autenticação, ou escreva nela a chave, e depois introduza o "
        "código de 6 dígitos que ela mostra."
    ),
    "Sign in": "Iniciar sessão",
    "Enter the 6-digit code from your authenticator app, or one of your recovery codes.": (
        "Introduza o código de 6 dígitos da sua app de autenticação, ou um dos seus códigos de recuperação."
    ),
    "Authenticator code": "Código do autenticador",
    "Set up an authenticator": "Configurar um autenticador",
    "Your account needs an authenticator before it can sign in.": (
        "A sua conta precisa de um autenticador para poder iniciar sessão."
    ),
    "This sign-in has expired; sign in again": "Este início de sessão expirou. Inicie sessão novamente",
    "Authenticator: off": "Autenticador: desativado",
    "Authenticator: on": "Autenticador: ativado",
    "Enter your password to set up an authenticator.": "Introduza a sua palavra-passe para configurar um autenticador.",
    "Enter your current password": "Introduza a sua palavra-passe atual",
    "Turn it on and signing in asks for a code from your authenticator app after the password.": (
        "Ative-o e, ao iniciar sessão, ser-lhe-á pedido um código da sua app de autenticação depois da palavra-passe."
    ),
    "New recovery codes": "Novos códigos de recuperação",
    "Your account needs it, so it can't be turned off.": "A sua conta precisa dele, por isso não pode ser desativado.",
    "Turn off": "Desativar",
    "Enter a current code from your authenticator app": "Introduza um código atual da sua app de autenticação",
    "{n} recovery codes left": "Restam {n} códigos de recuperação",
    "1 recovery code left": "Resta 1 código de recuperação",
    "Security": "Segurança",
    "Ask for a code from an authenticator app when signing in": (
        "Pedir um código de uma app de autenticação ao iniciar sessão"
    ),
    "Back": "Voltar",
    "Please log in again to continue.": "Inicie sessão novamente para continuar.",
    "6-digit code": "Código de 6 dígitos",
    "We sent a confirmation code to your email.": "Enviámos um código de confirmação para o seu email.",
    "Enter the 6-digit code": "Introduza o código de 6 dígitos",
    "Now check your new email address for another code.": "Agora procure outro código no seu novo endereço de email.",
    "A new code was sent to your new email address": "Foi enviado um novo código para o seu novo endereço de email",
    "Your email is changed. Log in with the new one.": "O seu email foi alterado. Inicie sessão com o novo.",
    "A new code has been sent": "Foi enviado um novo código",
    "Resend code": "Reenviar código",
    "Resend code ({seconds}s)": "Reenviar código ({seconds}s)",
    "Wait {seconds}s to resend": "Aguarde {seconds}s para reenviar",
    "Send code": "Enviar código",
    "Not {username}? Sign out": "Não é {username}? Terminar sessão",
    "Confirm your email": "Confirme o seu email",
    "Confirm": "Confirmar",
    "We sent a code to {email}": "Enviámos um código para {email}",
    "This code is no longer valid. Send a new one below.": ("Este código já não é válido. Envie um novo abaixo."),
    "Request a new code below to confirm your email.": ("Peça um novo código abaixo para confirmar o seu email."),
    "Wrong email? Edit": "Email errado? Editar",
    "Edit email address": "Editar endereço de email",
    "Enter an email address": "Introduza um endereço de email",
    "Your account has been created and you can already log in, but you have {days} days to confirm your email. "
    "After that you won't be able to log in until you confirm, and an unconfirmed account is deleted after "
    "{cleanup_days} days.": (
        "A sua conta foi criada e já pode iniciar sessão, mas tem {days} dias para confirmar o seu email. "
        "Depois disso, não poderá iniciar sessão até o confirmar, e uma conta não confirmada é eliminada "
        "após {cleanup_days} dias."
    ),
    "You have {days} days left to confirm your email, or you won't be able to log in. Unconfirmed "
    "accounts are deleted after {cleanup_days} days.": (
        "Restam-lhe {days} dias para confirmar o seu email; depois disso, não poderá iniciar sessão. As "
        "contas não confirmadas são eliminadas após {cleanup_days} dias."
    ),
    "Your account exists, but the {days}-day grace period to confirm your email has passed, so you "
    "can't log in until you confirm it. Unconfirmed accounts are deleted after {cleanup_days} days.": (
        "A sua conta existe, mas o prazo de {days} dias para confirmar o seu email já passou, por isso não "
        "pode iniciar sessão até o confirmar. As contas não confirmadas são eliminadas após {cleanup_days} dias."
    ),
    "Your email doesn't have to be confirmed. You can verify it here anytime, but there's no obligation to.": (
        "O seu email não precisa de confirmação. Pode verificá-lo aqui quando quiser, mas não é obrigatório."
    ),
    "Verify email": "Verificar email",
    "Account deletion pending": "Eliminação da conta pendente",
    "Account scheduled for deletion. You can cancel any time before then": (
        "A eliminação da conta está agendada. Pode cancelá-la a qualquer momento até lá"
    ),
    "Confirm your email address": "Confirme o seu endereço de email",
    "Dismiss": "Dispensar",
    "Optional, with no obligation to confirm": "Opcional, sem obrigação de confirmar",
    "This account is scheduled for permanent deletion.": "A eliminação definitiva desta conta está agendada.",
    "This account will be permanently deleted in {days} days.": (
        "Esta conta será eliminada definitivamente dentro de {days} dias."
    ),
    "Press back again to exit": "Prima Voltar novamente para sair",
    # statuses & feed verbs
    "Planned": "Planeado",
    "In progress": "Em curso",
    "Paused": "Em pausa",
    "Finished": "Terminado",
    "Recent activity": "Atividade recente",
    "Dropped": "Abandonado",
    "All": "Tudo",
    "wants to watch": "quer ver",
    "is watching": "está a ver",
    "paused": "pausou",
    "finished": "terminou",
    "dropped": "abandonou",
    # show production status
    "Airing": "Em exibição",
    "Ended": "Terminada",
    "Canceled": "Cancelada",
    "In production": "Em produção",
    # season/episode air status
    "Unaired": "Por emitir",
    "Aired": "Emitida",
    "Airs on {date}": "Estreia a {date}",
    # shared
    "Cancel": "Cancelar",
    "Save": "Guardar",
    "Remove rating": "Remover classificação",
    "Close": "Fechar",
    "Cannot reach server": "Não foi possível ligar ao servidor",
    "Films": "Filmes",
    "TV Shows": "Séries",
    "Status": "Estado",
    "Notifications": "Notificações",
    # library
    "Search your library…": "Pesquisar na sua biblioteca…",
    "Search films & shows…": "Pesquisar filmes e séries…",
    "Books": "Livros",
    "Search films, shows & books…": "Pesquisar filmes, séries e livros…",
    "Rating": "Classificação",
    "Notes": "Notas",
    "Enter a rating from 1 to 100": "Escreva uma classificação de 1 a 100",
    "Allow the camera to read the ISBN barcode on a book": ("Permita à câmara ler o código de barras ISBN de um livro"),
    "Look up": "Pesquisar",
    "Scan barcode": "Ler o código de barras",
    "Scan a book's barcode": "Leia o código de barras de um livro",
    "Point the camera at the barcode on the back of the book": (
        "Aponte a câmara para o código de barras na contracapa do livro"
    ),
    "Couldn't scan the barcode": "Não foi possível ler o código de barras",
    "Search by title": "Pesquisar por título",
    "That's not a book barcode": "Esse não é um código de barras de livro",
    "Type the ISBN": "Escreva o ISBN",
    "Light on or off": "Ligar ou desligar a luz",
    "Use this edition": "Usar esta edição",
    "Choose your edition": "Escolha a sua edição",
    "Edition: {details}": "Edição: {details}",
    "No editions listed": "Nenhuma edição listada",
    "Other languages": "Outros idiomas",
    "Show more": "Mostrar mais",
    "{n} pages (your count)": "{n} páginas (a sua contagem)",
    "1 page (your count)": "1 página (a sua contagem)",
    "Guessed": "Adivinhada",
    "Scanned": "Digitalizada",
    "On screen": "No ecrã",
    "Based on the book": "Baseado no livro",
    "Based on part of this book": "Baseado em parte deste livro",
    "Based on the full work": "Baseado na obra completa",
    "Also a film": "Também um filme",
    "Also a series": "Também uma série",
    "Also on screen": "Também no ecrã",
    "In your library": "Na sua biblioteca",
    "Books read": "Livros lidos",
    "Reading now": "A ler agora",
    "Pages read": "Páginas lidas",
    "Book": "Livro",
    "Want to read": "Quero ler",
    "Reading": "A ler",
    "Read": "Lido",
    "wants to read": "quer ler",
    "is reading": "está a ler",
    "finished reading": "acabou de ler",
    "Page": "Página",
    "pages": "páginas",
    "{n} pages": "{n} páginas",
    "{n} page": "{n} página",
    "My edition": "A minha edição",
    "Enter a page number": "Escreva um número de página",
    "Page {n} of {total}": "Página {n} de {total}",
    "Page {n}": "Página {n}",
    "p. {n}/{total}": "p. {n}/{total}",
    "+10": "+10",
    "+25": "+25",
    "Page {n} of {total} · {percent}%": "Página {n} de {total} · {percent}%",
    "Your library is empty": "A sua biblioteca está vazia",
    "Explore to find movies and shows to track.": "Explore para encontrar filmes e séries para acompanhar.",
    "No matches for this filter": "Nenhum resultado para este filtro",
    "Try a different tab, or clear the filters to see your whole library.": (
        "Experimente outro separador ou limpe os filtros para ver toda a sua biblioteca."
    ),
    "Clear filters": "Limpar filtros",
    "Clear search": "Limpar pesquisa",
    'Search Explore for "{query}"': 'Pesquisar "{query}" em Explorar',
    "Favorite": "Favorito",
    "Unfavorite": "Remover dos favoritos",
    "Edit": "Editar",
    "Open link": "Abrir ligação",
    "Already in your library": "Já está na sua biblioteca",
    "Delete": "Eliminar",
    "Watched next episode": "Vi o próximo episódio",
    "Episodes watched": "Episódios vistos",
    "Show favorites only": "Mostrar apenas favoritos",
    # explore
    'Added "{title}" to your library': '"{title}" foi adicionado à sua biblioteca',
    "Add to library": "Adicionar à biblioteca",
    "Trending": "Em destaque",
    "Popular": "Popular",
    # upcoming
    "TODAY": "HOJE",
    "1 DAY": "1 DIA",
    "{n} DAYS": "{n} DIAS",
    "{n} WK": "{n} SEM.",
    "{n} WKS": "{n} SEM.",
    "{n} MO": "{n} MÊS",
    "{n} MOS": "{n} MESES",
    "Film release": "Estreia do filme",
    "Nothing upcoming.\nShows you track will appear here when new episodes are scheduled.": (
        "Nada por vir.\nAs séries que segue aparecerão aqui quando novos episódios forem agendados."
    ),
    "Load older": "Carregar mais antigos",
    "Loading…": "A carregar…",
    # stats
    "Could not load stats": "Não foi possível carregar as estatísticas",
    "TOTAL WATCH TIME": "TEMPO TOTAL DE VISUALIZAÇÃO",
    "y": "a",
    "mo": "m",
    "d": "d",
    "h": "h",
    "m": "min",
    "Overview": "Resumo",
    "Films watched": "Filmes vistos",
    "Shows completed": "Séries terminadas",
    "Watching now": "A ver agora",
    "Avg rating": "Classificação média",
    "Activity": "Atividade",
    "Eps · 7 days": "Ep. · 7 dias",
    "Eps · 30 days": "Ep. · 30 dias",
    "Current streak": "Sequência atual",
    "Longest streak": "Maior sequência",
    "Most active day: {day}": "Dia mais ativo: {day}",
    "Most watched shows": "Séries mais vistas",
    # title & episode pages
    "Details": "Detalhes",
    "Episodes {avg}/100 ({n} rated)": "Episódios {avg}/100 ({n} classificados)",
    "Combined: {score}": "Combinada: {score}",
    'Marked "{title}" as rewatched': '"{title}" marcado como revisto',
    "Tap to log a rewatch · long-press to see/remove past rewatches": (
        "Toque para registar uma repetição · mantenha premido para ver/remover repetições passadas"
    ),
    "Mark this as finished before rewatching it": "Marque isto como terminado antes de o repetir",
    "Watch this episode before rewatching it": "Veja este episódio antes de o repetir",
    "No rewatches yet": "Ainda sem repetições",
    "Could not load rewatches": "Não foi possível carregar as repetições",
    "Remove this rewatch": "Remover esta repetição",
    "Could not remove that rewatch. Please try again.": "Não foi possível remover essa repetição. Tente novamente.",
    "Rewatch": "Repetir",
    "{n}×": "{n}×",
    "Episodes": "Episódios",
    "This show isn't linked to the catalog, so episodes and poster are unavailable.": (
        "Esta série não está ligada ao catálogo, por isso os episódios e o cartaz não estão disponíveis."
    ),
    "Link to catalog": "Ligar ao catálogo",
    "Search": "Pesquisar",
    "No matches found": "Nenhum resultado encontrado",
    'Linked to "{title}"': 'Ligado a "{title}"',
    "Season": "Temporada",
    "{name} · {n} eps": "{name} · {n} ep.",
    "{name} · {n} ep": "{name} · {n} ep.",
    "{n} episodes": "{n} episódios",
    "1 episode": "1 episódio",
    "1 season": "1 temporada",
    "Could not load episodes": "Não foi possível carregar os episódios",
    "Mark watched": "Marcar como visto",
    "Tap to unmark · long-press to log a rewatch": (
        "Toque para desmarcar · mantenha premido para registar uma repetição"
    ),
    "Tap to undo last rewatch · long-press to log another": (
        "Toque para desfazer a última repetição · mantenha premido para registar outra"
    ),
    "Rate": "Classificar",
    "Rating removed": "Classificação removida",
    "Your rating": "A sua classificação",
    "Your rating: {rating}/100": "A sua classificação: {rating}/100",
    "Rate {name}": "Classificar {name}",
    "Mark season watched": "Marcar a temporada como vista",
    "Unmark season as watched": "Desmarcar a temporada como vista",
    "Mark whole show watched": "Marcar toda a série como vista",
    "Unmark whole show as watched": "Desmarcar toda a série como vista",
    "Mark earlier episodes too?": "Marcar também os episódios anteriores?",
    "You skipped {count} unwatched episode(s) before this one. Mark them as watched as well?": (
        "Saltou {count} episódio(s) por ver antes deste. Quer marcá-los também como vistos?"
    ),
    "No, just this one": "Não, só este",
    "Mark them too": "Marcá-los também",
    "Could not mark all earlier episodes. Please try again": (
        "Não foi possível marcar todos os episódios anteriores. Tente novamente"
    ),
    "Unmark later episodes too?": "Desmarcar também os episódios posteriores?",
    "{count} later episode(s) are still marked watched. Unmark them as well?": (
        "Ainda há {count} episódio(s) posteriores marcados como vistos. Quer desmarcá-los também?"
    ),
    "Unmark them too": "Desmarcá-los também",
    "Could not unmark all later episodes. Please try again": (
        "Não foi possível desmarcar todos os episódios posteriores. Tente novamente"
    ),
    "Could not mark season(s) {seasons}. Please try again": (
        "Não foi possível marcar a(s) temporada(s) {seasons}. Tente novamente"
    ),
    "Cast & crew": "Elenco e equipa técnica",
    "Director": "Realizador",
    "Creator": "Criador",
    "Comments": "Comentários",
    "{eps}/{total} episodes · {pct}%": "{eps}/{total} episódios · {pct}%",
    "Could not load this title": "Não foi possível carregar este título",
    "{seasons} seasons": "{seasons} temporadas",
    "{start}–present": "{start}–presente",
    "{count} ratings": "{count} classificações",
    "1 rating": "1 classificação",
    "Renar · 1 rating": "Renar · 1 classificação",
    "1 ep": "1 ep.",
    "1 ep · 7d · {streak}d streak": "1 ep. · 7d · sequência de {streak}d",
    "New episode: {show}": "Novo episódio: {show}",
    "{code} · {name} · aired {date}": "{code} · {name} · emitido a {date}",
    "Renar · {count} ratings": "Renar · {count} classificações",
    "TMDB · {count} votes": "TMDB · {count} votos",
    "Episode": "Episódio",
    "Season {n}": "Temporada {n}",
    "Episode {n}": "Episódio {n}",
    "Compact": "Compacto",
    "Abbreviated": "Abreviado",
    "Always S01E05": "Sempre S01E05",
    "Rings": "Anéis",
    "Capsule bar": "Barra em cápsula",
    "Percent chips": "Etiquetas de percentagem",
    "Full text": "Texto completo",
    "Episode not found": "Episódio não encontrado",
    "Guest cast": "Elenco convidado",
    "Could not load this episode": "Não foi possível carregar este episódio",
    # notifications
    "Mark all read": "Marcar tudo como lido",
    "Mark as read": "Marcar como lido",
    "Read again": "Ler outra vez",
    "Delete all": "Eliminar tudo",
    "No notifications yet.\nNew episodes of shows you track will show up here.": (
        "Ainda não há notificações.\nNovos episódios das séries que segue aparecerão aqui."
    ),
    # social
    "Find people": "Encontrar pessoas",
    "Feed": "Novidades",
    "Find": "Procurar",
    "Following": "A seguir",
    "Social": "Social",
    "Your feed is empty. Follow people in Find!": "Ainda não há novidades. Siga pessoas em Procurar!",
    "Follow": "Seguir",
    "Unfollow": "Deixar de seguir",
    "No users found": "Nenhum utilizador encontrado",
    "You are not following anyone yet": "Ainda não segue ninguém",
    "{eps}/{total} eps": "{eps}/{total} ep.",
    "{eps}/1 ep": "{eps}/1 ep.",
    "1 saved": "1 guardado",
    "{n} saved": "{n} guardados",
    "1 follower": "1 seguidor",
    "{n} followers": "{n} seguidores",
    "1 following": "1 a seguir",
    "{n} following": "{n} a seguir",
    "{eps} eps": "{eps} ep.",
    "TV Show · Episode grades": "Série · Notas dos episódios",
    "TV Show · Season": "Série · Temporada",
    # user profile
    "{time} watched": "{time} vistos",
    "Nothing saved yet": "Ainda nada guardado",
    # comments
    "Write a comment…": "Escreva um comentário…",
    # episode grade grid
    "Share episode grades": "Partilhar as notas dos episódios",
    "My grades": "As minhas notas",
    "Renar average": "Média do Renar",
    "TMDB average": "Média do TMDB",
    "Could not load episode grades": "Não foi possível carregar as notas dos episódios",
    "No episodes to show yet": "Ainda não há episódios para mostrar",
    # share card rating
    "My rating on share cards": "A minha classificação nas imagens partilhadas",
    "Share images show your own rating instead of the community average.": (
        "As imagens que partilha mostram a sua classificação em vez da média da comunidade."
    ),
    # library page size
    "Library page size": "Tamanho da página da biblioteca",
    "Items loaded at a time while you scroll your library.": (
        "Itens carregados de cada vez ao percorrer a sua biblioteca."
    ),
    "Choose how many items load at a time with Premium": (
        "Escolha quantos itens são carregados de cada vez com o Premium"
    ),
    "Could not save this setting": "Não foi possível guardar esta definição",
    "Still saving the last change.": "Ainda a guardar a última alteração.",
    # season rating
    "Rate season": "Classificar a temporada",
    "Season rating: {n}": "Classificação da temporada: {n}",
    "Season finished. You can rate it now": "Temporada terminada. Já a pode classificar",
    # diary
    "Diary": "Diário",
    "Everything you watched, day by day": "Tudo o que viu, dia a dia",
    "From": "De",
    "To": "Até",
    "Clear dates": "Limpar datas",
    "Nothing watched yet": "Ainda não viu nada",
    "Nothing watched matches these filters": "Nada do que viu corresponde a estes filtros",
    # comments (cont.)
    "Newest first": "Mais recentes primeiro",
    "Oldest first": "Mais antigos primeiro",
    # month abbreviations (media_labels.format_date)
    "Jan": "jan",
    "{day} {month} {year}": "{day} {month} {year}",
    "Feb": "fev",
    "Mar": "mar",
    "Apr": "abr",
    "May": "mai",
    "Jun": "jun",
    "Jul": "jul",
    "Aug": "ago",
    "Sep": "set",
    "Oct": "out",
    "Nov": "nov",
    "Dec": "dez",
    "Could not load comments": "Não foi possível carregar os comentários",
    "Load more comments": "Carregar mais comentários",
    "No comments yet. Be the first!": "Ainda não há comentários. Escreva o primeiro!",
    "Reply": "Responder",
    "Deleted comment": "Comentário eliminado",
    "Write a reply…": "Escreva uma resposta…",
    "1 reply": "1 resposta",
    "{n} replies": "{n} respostas",
    "Hide replies": "Ocultar respostas",
    "Report": "Denunciar",
    "Unreport": "Retirar denúncia",
    "Comment reported": "Comentário denunciado",
    "Report removed": "Denúncia retirada",
    # blocking, and reporting reviews and profiles
    "Review reported": "Crítica denunciada",
    "Profile reported": "Perfil denunciado",
    "Block": "Bloquear",
    "Block author": "Bloquear autor",
    "Block {username}?": "Bloquear {username}?",
    "You won't see each other's comments, reviews or profile, and you'll stop following each other.": (
        "Não verão os comentários, as críticas nem o perfil um do outro, e deixarão de se seguir."
    ),
    "{username} blocked": "{username} bloqueado",
    "{username} unblocked": "{username} desbloqueado",
    "Blocked users": "Utilizadores bloqueados",
    "Unblock": "Desbloquear",
    "Badges": "Insígnias",
    "Badge": "Insígnia",
    "No badges yet": "Ainda não há insígnias",
    "You earned a badge": "Ganhou uma insígnia",
    "View badge": "Ver a insígnia",
    "Show all {n}": "Mostrar as {n}",
    "Earned {date}": "Conquistada em {date}",
    "Silver": "Prata",
    "Gold": "Ouro",
    "On air": "No ar",
    "Binge": "Maratona",
    "Premiere night": "Noite de estreia",
    "Finale": "Grande final",
    "Daily streak": "Sequência diária",
    "Daily streak: {days} · longest {longest}": "Sequência diária: {days} · maior {longest}",
    "{n} day": "{n} dia",
    "{n} days": "{n} dias",
    "{n} day in a row": "{n} dia seguido",
    "{n} days in a row": "{n} dias seguidos",
    "An episode within a day of airing": "Um episódio no dia da exibição ou no seguinte",
    "{n} episodes within a day of airing": "{n} episódios no dia da exibição ou no seguinte",
    "An episode in 24 hours": "Um episódio em 24 horas",
    "{n} episodes in 24 hours": "{n} episódios em 24 horas",
    "A season premiere within a day of airing": "Uma estreia de temporada no dia da exibição ou no seguinte",
    "Season premieres of {n} shows within a day of airing": (
        "Estreias de temporada de {n} séries no dia da exibição ou no seguinte"
    ),
    "A series finale within a day of airing": "O final de uma série no dia da exibição ou no seguinte",
    "{n} series finales within a day of airing": "Os finais de {n} séries no dia da exibição ou no seguinte",
    "You haven't blocked anyone": "Não bloqueou ninguém",
    "Like": "Gosto",
    "Unlike": "Remover gosto",
    # profile
    "Saved": "Guardados",
    "Watched": "Visto",
    "Followers": "Seguidores",
    "Could not load profile": "Não foi possível carregar o perfil",
    "Account": "Conta",
    "Edit profile": "Editar perfil",
    "Name, email and photo": "Nome, email e foto",
    "Change password": "Alterar palavra-passe",
    "Activity feed": "Novidades da atividade",
    "Appearance": "Aparência",
    "Theme": "Tema",
    "Language": "Idioma",
    "Session": "Sessão",
    "Sign out": "Terminar sessão",
    "About": "Sobre",
    "Server version": "Versão do servidor",
    # in-app update (Profile → App version)
    "{current} · {latest} available": "{current} · {latest} disponível",
    "Update": "Atualizar",
    "Downloading… {percent}%": "A transferir… {percent}%",
    "Renar {version} is available": "O Renar {version} está disponível",
    # desktop in-app updater (Settings › Updates, the banner)
    "Renar {version} is installed. It starts when you close Renar.": (
        "O Renar {version} está instalado. Abre quando fechar o Renar."
    ),
    "Ready to install": "Pronto para instalar",
    "Not checked yet": "Ainda não verificado",
    "This copy was built from source. Update it with git pull and a new build.": (
        "Esta cópia foi compilada a partir do código-fonte. Atualize-a com git pull e uma nova compilação."
    ),
    "Up to date. Checked at {time}.": "Atualizado. Verificado às {time}.",
    "Renar {version} has no build for this system yet.": ("O Renar {version} ainda não tem versão para este sistema."),
    "Renar {version} isn't signed with Renar's release key, so it isn't offered.": (
        "O Renar {version} não está assinado com a chave de lançamento do Renar, por isso não é oferecido."
    ),
    "Renar {version} is skipped.": "O Renar {version} foi ignorado.",
    "The download stopped getting data, so it wasn't installed. Try again.": (
        "A transferência deixou de receber dados, por isso não foi instalada. Tente novamente."
    ),
    "The download took longer than 30 minutes and was stopped. Try again.": (
        "A transferência demorou mais de 30 minutos e foi interrompida. Tente novamente."
    ),
    "This build can't check downloads, so the update wasn't installed.": (
        "Esta compilação não consegue verificar as transferências, por isso a atualização não foi instalada."
    ),
    "No permission to update Renar, so it wasn't changed.": (
        "Sem permissão para atualizar o Renar, por isso não foi alterado."
    ),
    "The update is already being installed.": "A atualização já está a ser instalada.",
    "No downloaded update is ready to install. Tap Update first.": (
        "Não há nenhuma atualização transferida pronta para instalar. Toque primeiro em Atualizar."
    ),
    "Couldn't install the update, so Renar is unchanged. Get the new version from {url}.": (
        "Não foi possível instalar a atualização, por isso o Renar continua igual. Obtenha a nova versão em {url}."
    ),
    "Update and restart": "Atualizar e reiniciar",
    "Check for updates automatically": "Verificar atualizações automaticamente",
    "Check now": "Verificar agora",
    "Skip this version": "Ignorar esta versão",
    "Stop skipping": "Deixar de ignorar",
    "Updates": "Atualizações",
    "The download didn't match its checksum or size, so it wasn't installed. Try again.": (
        "A transferência não corresponde à soma de verificação nem ao tamanho, "
        "por isso não foi instalada. Tente novamente."
    ),
    "The download isn't signed with Renar's release key, so it wasn't installed.": (
        "A transferência não está assinada com a chave de lançamento do Renar, por isso não foi instalada."
    ),
    "Couldn't download the update. Check your connection and try again.": (
        "Não foi possível transferir a atualização. Verifique a ligação e tente novamente."
    ),
    "The download took longer than 30 minutes and was stopped. Tap Update to continue where it stopped.": (
        "A transferência demorou mais de 30 minutos e foi interrompida. "
        "Toque em Atualizar para continuar de onde parou."
    ),
    "The update is larger than 200 MB, so it wasn't downloaded.": (
        "A atualização tem mais de 200 MB, por isso não foi transferida."
    ),
    "A newer version is larger than 200 MB, so Renar can't download it here.": (
        "Uma versão mais recente tem mais de 200 MB, por isso o Renar não a pode transferir aqui."
    ),
    "The update's download address isn't https, so it wasn't downloaded.": (
        "O endereço de transferência da atualização não é https, por isso não foi transferida."
    ),
    "A newer version's download address isn't https, so Renar won't download it.": (
        "O endereço de transferência de uma versão mais recente não é https, por isso o Renar não a transferirá."
    ),
    "Couldn't check for updates. Try again later.": ("Não foi possível procurar atualizações. Tente mais tarde."),
    "A plain-http server address saved by an older version was removed: this app uses https servers only.": (
        "Foi removido um endereço de servidor em http simples "
        "guardado por uma versão anterior: a app usa apenas servidores https."
    ),
    "Allow Renar to install updates, then tap Update again.": (
        "Permita que o Renar instale atualizações e depois toque em Atualizar novamente."
    ),
    "Couldn't start the installer.": "Não foi possível abrir o instalador.",
    "Checked and ready. If Play Protect blocks it, tap More details, then Install anyway.": (
        "Verificada e pronta. Se o Play Protect a bloquear, toque em Mais detalhes e depois em Instalar mesmo assim."
    ),
    "Unavailable": "Indisponível",
    "Current password": "Palavra-passe atual",
    "New password (min 8 chars)": "Nova palavra-passe (mín. 8 caracteres)",
    "Password changed": "Palavra-passe alterada",
    "Gruvbox soft": "Gruvbox suave",
    "Default": "Predefinido",
    "Default theme": "Tema predefinido",
    "Light theme": "Tema claro",
    "Dark theme": "Tema escuro",
    "Midnight violet": "Violeta meia-noite",
    "Light": "Claro",
    "Gruvbox hard": "Gruvbox duro",
    "Gruvbox light": "Gruvbox claro",
    "Nord": "Nord",
    "Dracula": "Dracula",
    "Solarized light": "Solarized claro",
    "Solarized dark": "Solarized escuro",
    "Catppuccin mocha": "Catppuccin mocha",
    "Monokai": "Monokai",
    "One Dark": "One Dark",
    "Everforest": "Everforest",
    "Everforest light": "Everforest claro",
    "Catppuccin latte": "Catppuccin latte",
    "Ayu dark": "Ayu escuro",
    "Ayu light": "Ayu claro",
    # edit profile
    "Applying…": "A aplicar…",
    "An image is still being applied.": "Ainda está a ser aplicada uma imagem.",
    "Photo updated ✓": "Foto atualizada ✓",
    "Upload failed": "Falha no carregamento",
    "No file selected": "Nenhum ficheiro selecionado",
    "Could not read that file": "Não foi possível ler esse ficheiro",
    "Uploading…": "A carregar…",
    'Type "{username}" to confirm': 'Escreva "{username}" para confirmar',
    "Username does not match": "O nome de utilizador não corresponde",
    "Delete account?": "Eliminar conta?",
    (
        "Your account, library, episode history, comments and follows will be deleted "
        "after a waiting period. Until it ends, you can cancel from your profile."
    ): (
        "A sua conta, a biblioteca, o histórico de episódios, os comentários e as pessoas que segue serão "
        "eliminados após um período de espera. Até ao fim desse período, pode cancelar no seu perfil."
    ),
    "Delete forever": "Eliminar para sempre",
    "Profile saved": "Perfil guardado",
    "Your email changes to {email} once you enter the codes we sent.": (
        "O seu email muda para {email} assim que introduzir os códigos que lhe enviámos."
    ),
    "Enter the code": "Introduza o código",
    "This account has an authenticator: enter its code too.": (
        "Esta conta tem um autenticador: introduza também o seu código."
    ),
    "Cancel the change": "Cancelar a alteração",
    "Email change cancelled": "Alteração de email cancelada",
    "Your email change to {email} isn't confirmed yet. Until then you keep using your current one.": (
        "A alteração do seu email para {email} ainda não está confirmada. Até lá, continua a usar o atual."
    ),
    "Profile settings": "Definições do perfil",
    "Save changes": "Guardar alterações",
    "Delete account…": "Eliminar conta…",
    # import
    "Import": "Importar",
    "Overall progress": "Progresso geral",
    "Import failed: {error}": "Falha na importação: {error}",
    "Import complete": "Importação concluída",
    "{n} updated with new data": "{n} atualizados com novos dados",
    "1 updated with new data": "1 atualizado com novos dados",
    "{n} already in your library": "{n} já na sua biblioteca",
    "Go to library": "Ir para a biblioteca",
    "Matching shows": "A identificar séries",
    "Importing episode history": "A importar o histórico de episódios",
    "Matching movies": "A identificar filmes",
    "Importing comments": "A importar comentários",
    "Importing rewatches": "A importar repetições",
    "Couldn't match ({n})": "Sem correspondência ({n})",
    "These may not be in the catalog yet, or the title didn't match closely enough. Try re-running the import later.": (
        "Podem ainda não estar no catálogo, ou o título não era suficientemente parecido. Tente repetir a "
        "importação mais tarde."
    ),
    # export
    "Export your data": "Exportar os seus dados",
    "Download everything Renar stores about your account": "Transfira tudo o que o Renar guarda sobre a sua conta",
    "Request export": "Pedir exportação",
    "Download": "Transferir",
    "Queued…": "Na fila…",
    "Preparing your export…": "A preparar a sua exportação…",
    "Your export is ready.": "A sua exportação está pronta.",
    "Export failed: {error}": "A exportação falhou: {error}",
    "Requesting…": "A pedir…",
    "Could not save the file": "Não foi possível guardar o ficheiro",
    "Request a new export": "Pedir uma nova exportação",
    "Retry export": "Tentar exportar novamente",
    "A full copy of everything Renar knows about your account, ready to download.": (
        "Uma cópia completa de tudo o que o Renar sabe sobre a sua conta, pronta para transferir."
    ),
    (
        "Available to every account. A fresh export can be requested every 7 days "
        "(1 day for premium). Premium never changes whether you can export, only how "
        "often and how quickly."
    ): (
        "Disponível para todas as contas. Pode pedir uma nova exportação a cada 7 dias (1 dia com o "
        "Premium). O Premium nunca altera a possibilidade de exportar, apenas a frequência e a rapidez."
    ),
    # import (unified: backend auto-detects the origin)
    "Restore a Renar export, or migrate from TV Time": "Restaure uma exportação do Renar ou migre do TV Time",
    "Choose export file": "Escolher ficheiro de exportação",
    "Restoring profile settings": "A restaurar as definições do perfil",
    "Importing library": "A importar a biblioteca",
    "Restoring follows": "A restaurar as pessoas que segue",
    "Library entries added": "Itens adicionados à biblioteca",
    "Episodes recorded": "Episódios registados",
    "Comments imported": "Comentários importados",
    "Shows matched": "Séries encontradas",
    "Movies matched": "Filmes encontrados",
    "Rewatches recorded": "Repetições registadas",
    "Follows restored": "Pessoas seguidas restauradas",
    "Blocks restored": "Bloqueios restaurados",
    "{n} entries already in your library": "{n} já estavam na sua biblioteca",
    "1 entry already in your library": "1 já estava na sua biblioteca",
    "{n} follows already in place": "{n} pessoas já eram seguidas",
    "1 follow already in place": "1 pessoa já era seguida",
    "{n} comments couldn't be reattached": "Não foi possível voltar a associar {n} comentários",
    "1 comment couldn't be reattached": "Não foi possível voltar a associar 1 comentário",
    "Importing lists": "A importar as listas",
    "Importing reviews": "A importar as críticas",
    "Restoring pictures": "A restaurar as imagens",
    "Lists restored": "Listas restauradas",
    "Reviews restored": "Críticas restauradas",
    "Pictures restored": "Imagens restauradas",
    "{n} reviews couldn't be restored": "Não foi possível restaurar {n} críticas",
    "1 review couldn't be restored": "Não foi possível restaurar 1 crítica",
    "{n} pictures couldn't be restored": "Não foi possível restaurar {n} imagens",
    "1 picture couldn't be restored": "Não foi possível restaurar 1 imagem",
    "Source": "Origem",
    "Choose a source above first": "Escolha primeiro uma origem acima",
    "{n} failed due to a server error, try re-running the import": (
        "{n} falharam devido a um erro do servidor. Tente repetir a importação"
    ),
    (
        "Pick where your export is from below, then upload the file. Renar checks "
        "it matches before importing anything, so a wrong guess never overwrites "
        "your library."
    ): (
        "Indique abaixo a origem da sua exportação e depois carregue o ficheiro. O Renar verifica se "
        "corresponde antes de importar qualquer coisa, por isso uma escolha errada nunca substitui a sua "
        "biblioteca."
    ),
    # premium
    "Premium": "Premium",
    "Verified": "Verificado",
    "Reviewer": "Crítico",
    "First crew": "Primeira tripulação",
    "First crew: helped test Renar before its release": (
        "Primeira tripulação: ajudou a testar o Renar antes do lançamento"
    ),
    "Yours for life": "Seu para sempre",
    "Active until {date}": "Ativo até {date}",
    "Not active": "Não ativo",
    "Ask the server admin to activate premium on your account.": (
        "Peça à administração do servidor para ativar o Premium na sua conta."
    ),
    "Badge, colors and custom posters": "Emblema, cores e cartazes personalizados",
    "Preview": "Pré-visualização",
    "Style": "Estilo",
    "Ring around your photo": "Anel à volta da sua foto",
    "Username color": "Cor do nome de utilizador",
    "Verification": "Verificação",
    "Your account is verified": "A sua conta está verificada",
    "Verification request pending": "Pedido de verificação pendente",
    "Withdraw request": "Retirar pedido",
    "Request verification": "Pedir verificação",
    "Verification is a Premium add-on for public figures: opt in and your badge upgrades from Premium to Verified.": (
        "A verificação é um complemento do Premium para figuras públicas: ative-a e o seu emblema passa de "
        "Premium a Verificado."
    ),
    "Custom posters": "Cartazes personalizados",
    "Changing posters is a premium feature.": "Mudar os cartazes é uma funcionalidade premium.",
    "About premium": "Sobre o Premium",
    "Change poster": "Mudar cartaz",
    "Poster updated": "Cartaz atualizado",
    "Official posters": "Cartazes oficiais",
    "No alternate posters found": "Não foram encontrados cartazes alternativos",
    "Could not load posters": "Não foi possível carregar os cartazes",
    "Upload image": "Carregar imagem",
    "Use default poster": "Usar o cartaz predefinido",
    "Custom backdrops": "Fundos personalizados",
    "Changing backdrops is a premium feature.": "Mudar os fundos é uma funcionalidade premium.",
    "Change backdrop": "Mudar fundo",
    "Backdrop updated": "Fundo atualizado",
    "Official backdrops": "Fundos oficiais",
    "No alternate backdrops found": "Não foram encontrados fundos alternativos",
    "Could not load backdrops": "Não foi possível carregar os fundos",
    "Use default backdrop": "Usar o fundo predefinido",
    "Custom episode stills": "Imagens de episódio personalizadas",
    "Changing episode stills is a premium feature.": "Mudar as imagens de episódio é uma funcionalidade premium.",
    "Change episode still": "Mudar imagem do episódio",
    "Episode still updated": "Imagem do episódio atualizada",
    "Official stills": "Imagens oficiais",
    "No alternate stills found": "Não foram encontradas imagens alternativas",
    "Could not load stills": "Não foi possível carregar as imagens",
    "Use default still": "Usar a imagem predefinida",
    "Background image": "Imagem de fundo",
    "Upload an image to show behind your profile header.": (
        "Carregue uma imagem para mostrar atrás do cabeçalho do seu perfil."
    ),
    "Upload background image": "Carregar imagem de fundo",
    "Remove background": "Remover fundo",
    # upcoming countdowns (past)
    "1 DAY AGO": "HÁ 1 DIA",
    "{n} DAYS AGO": "HÁ {n} DIAS",
    "{n} WK AGO": "HÁ {n} SEM.",
    "{n} WKS AGO": "HÁ {n} SEM.",
    "{n} MO AGO": "HÁ {n} MÊS",
    "{n} MOS AGO": "HÁ {n} MESES",
    "{n} YR AGO": "HÁ {n} ANO",
    "{n} YRS AGO": "HÁ {n} ANOS",
    "Today": "Hoje",
    "Coming up": "Mais adiante",
    "Back to today": "Voltar a hoje",
    # ranking, ratings, genres, premium, avatar/background pickers
    "#{rank}": "#{rank}",
    "Avg {avg} · {count} rated": "Média {avg} · {count} classificados",
    "By day of week": "Por dia da semana",
    "Could not load ranking": "Não foi possível carregar o ranking",
    "Custom photo ring & username color": "Anel da foto e cor do nome personalizados",
    "Custom posters, backdrops & episode stills": "Cartazes, fundos e imagens de episódio personalizados",
    "Custom profile background image": "Imagem de fundo do perfil personalizada",
    "Custom watch-status colors": "Cores personalizadas dos estados de visualização",
    "Dislike": "Não gosto",
    "Drag to choose what part is visible": "Arraste para escolher a parte visível",
    "Extra app themes": "Temas extra da app",
    "Genres": "Géneros",
    "Leaderboard rankings": "Posição nos rankings",
    "More episode label formats": "Mais formatos de etiqueta de episódio",
    "No genres yet": "Ainda sem géneros",
    "No ratings yet": "Ainda sem classificações",
    "No shows watched yet": "Ainda não viu nenhuma série",
    "Position your photo": "Posicione a sua foto",
    "Premium badge next to your name": "Emblema premium ao lado do seu nome",
    "Premium unlocks your rank by total watch time": (
        "O Premium desbloqueia a sua posição por tempo total de visualização"
    ),
    "Priority access to free features": "Acesso prioritário às funcionalidades gratuitas",
    "Ranking": "Ranking",
    "Rankings are a premium feature": "Os rankings são uma funcionalidade premium",
    "Rating distribution": "Distribuição das classificações",
    "Ratings": "Classificações",
    "Remove dislike": 'Remover "Não gosto"',
    "Requires Premium": "Requer o Premium",
    "Tap to see what premium unlocks": "Toque para ver o que o Premium desbloqueia",
    "Total rated": "Total com classificação",
    "Unlock more themes with Premium": "Desbloqueie mais temas com o Premium",
    "Verified badge for public figures": "Emblema de verificação para figuras públicas",
    "What premium includes": "O que o Premium inclui",
    "Your profile photo sits in the circle. Drag to choose what shows behind it": (
        "A sua foto de perfil está no círculo. Arraste para escolher o que aparece atrás dela"
    ),
    "of {total}": "de {total}",
    "of {total} · {standing}": "de {total} · {standing}",
    "#{rank} of {total}": "#{rank} de {total}",
    "#{rank} of {total} · {standing}": "#{rank} de {total} · {standing}",
    "top {pct}%": "entre os {pct}% melhores",
    "bottom {pct}%": "entre os {pct}% piores",
    "Premium unlocks your ranking": "O Premium desbloqueia a sua posição no ranking",
    "{week} eps · 7d · {streak}d streak": "{week} ep. · 7d · sequência de {streak}d",
    # home
    "Home": "Início",
    "Continue-watching hero": "Cartão para continuar a ver",
    "Show a large featured card for your most recent watch at the top of Home.": (
        "Mostra no topo do Início um cartão grande com o que viu mais recentemente."
    ),
    "Show original titles": "Mostrar títulos originais",
    "Always show each title in its original language instead of yours.": (
        "Mostra sempre cada título no idioma original em vez de no seu."
    ),
    "Open on Home": "Abrir no Início",
    "Launch into Home instead of Library.": "Começar no Início em vez de na Biblioteca.",
    "CONTINUE": "CONTINUAR",
    "Mark next episode watched": "Marcar próximo episódio como visto",
    "Mark as watched": "Marcar como visto",
    "ALSO IN PROGRESS": "TAMBÉM EM CURSO",
    "Nothing in progress": "Nada em curso",
    "Pick something up on your library to see it here.": "Comece algo da sua biblioteca para o ver aqui.",
    "See full library →": "Ver toda a biblioteca →",
    # home progress style
    "Home progress style": "Estilo de progresso no Início",
    "Colors & styles": "Cores e estilos",
    "Unlock custom colors with Premium": "Desbloqueie cores personalizadas com o Premium",
    "Choose how season and series progress show up on Home.": (
        "Escolha como o progresso das temporadas e das séries aparece no Início."
    ),
    "Colors": "Cores",
    "Season progress color": "Cor do progresso da temporada",
    "Series progress color": "Cor do progresso da série",
    "Custom colors are a Premium feature.": "As cores personalizadas são uma funcionalidade premium.",
    "Unlock with Premium": "Desbloquear com o Premium",
    "More Home progress styles & colors": "Mais estilos e cores de progresso no Início",
    "Unlock more styles with Premium": "Desbloqueie mais estilos com o Premium",
    "Set as default": "Definir como predefinido",
    "Apply this hex color": "Aplicar esta cor hexadecimal",
    # episode label style
    "Episode label": "Etiqueta do episódio",
    "Choose how season and episode numbers show up next to episode titles.": (
        "Escolha como os números de temporada e episódio aparecem ao lado do título dos episódios."
    ),
    # library updates
    "Remove": "Remover",
    'Remove "{title}"?': 'Remover "{title}"?',
    "This will also erase its logged progress and rating. It can't be undone.": (
        "Isto também apaga o progresso e a classificação registados e não pode ser desfeito."
    ),
    "Mark as {status}": "Marcar como {status}",
    # library status colors
    "Status colors": "Cores dos estados",
    "Choose an accent color for each status. It shows up as the badge bar on Library cards.": (
        "Escolha uma cor de destaque para cada estado. Aparece como a barra de etiqueta nos cartões da Biblioteca."
    ),
    "Custom status colors are a Premium feature.": "As cores de estado personalizadas são uma funcionalidade premium.",
    # appearance colors (pill colors tab)
    "Pill colors": "Cores das etiquetas",
    "Countdown pill": "Etiqueta da contagem decrescente",
    "Choose a color for each countdown tier on Upcoming: today/tomorrow, this week, later, and past.": (
        "Escolha uma cor para cada fase da contagem decrescente em Próximos: hoje/amanhã, esta semana, mais "
        "tarde e passado."
    ),
    "Today / tomorrow": "Hoje / amanhã",
    "This week": "Esta semana",
    "Later": "Mais tarde",
    "Weeks out": "Daqui a semanas",
    "Past": "Passado",
    "A few days ago": "Há alguns dias",
    # comments
    "Post": "Publicar",
    # welcome / onboarding
    "Welcome to Renar": "Boas-vindas ao Renar",
    "Your films, shows & books in one place. Here's a quick look at what's where.": (
        "Os seus filmes, séries e livros num só lugar. Veja rapidamente onde está cada coisa."
    ),
    (
        "Your continue-watching hub: pick up where you left off. The logo in the top-left corner (shown the same way "
        "on every other tab) always brings you back here."
    ): (
        "O seu ponto de partida para continuar a ver: retome de onde ficou. O logótipo no canto superior "
        "esquerdo (igual em todos os separadores) trá-lo sempre de volta aqui."
    ),
    "Everything you're watching, watched, or plan to watch. Add titles and track progress season by season.": (
        "Tudo o que está a ver, viu ou planeia ver. Adicione títulos e acompanhe o progresso temporada a temporada."
    ),
    "Discover new films and shows, browse by genre, and see what's trending.": (
        "Descubra novos filmes e séries, navegue por género e veja o que está em destaque."
    ),
    "New episodes and releases for the titles you follow, so you never miss a premiere.": (
        "Novos episódios e lançamentos dos títulos que segue, para nunca perder uma estreia."
    ),
    "Your watch time, ratings, and genre breakdown: a look back at everything you've watched.": (
        "O seu tempo de visualização, as classificações e a distribuição por género: um resumo de tudo o que viu."
    ),
    "Profile & friends": "Perfil e amigos",
    "Customize your profile, follow friends, and see their activity from the Profile tab.": (
        "Personalize o seu perfil, siga amigos e veja a atividade deles no separador Perfil."
    ),
    "Get Started": "Começar",
    "Next": "Seguinte",
    "Previous": "Anterior",
    "Skip": "Saltar",
    "Tap the highlighted logo above to continue": "Toque no logótipo destacado acima para continuar",
    "Tap the highlighted tab below to continue": "Toque no separador destacado abaixo para continuar",
    # episode
    "No more episodes": "Sem mais episódios",
    # about
    "About Renar": "Sobre o Renar",
    "The name, the mark and the palette": "O nome, a marca e a paleta",
    "The journey, and the vessel that holds it.": "A jornada, e o vaso que a contém.",
    "The name": "O nome",
    'Where "Renar" comes from, and how it\'s said.': 'De onde vem "Renar", e como se pronuncia.',
    "The mark & the palette": "A marca e a paleta",
    "Legal": "Legal",
    "Data sources, privacy policy and terms": "Fontes de dados, política de privacidade e termos",
    "Content data": "Dados de conteúdo",
    "Where Renar's film, TV and book data comes from.": "De onde vêm os dados de filmes, séries e livros do Renar.",
    "Renar uses The Movie Database (TMDB) to fetch posters, titles, and episode data.": (
        "O Renar usa o The Movie Database (TMDB) para obter cartazes, títulos e dados de episódios."
    ),
    "TheTVDB is used as a fallback when TMDB has no match for a title.": (
        "O TheTVDB é usado como alternativa quando o TMDB não encontra correspondência para um título."
    ),
    "Policies": "Políticas",
    "Where to find our legal documents.": "Onde encontrar os nossos documentos legais.",
    "Privacy Policy": "Política de Privacidade",
    "Terms of Service": "Termos de Serviço",
    "I'm 14 or older and I accept the {terms} and the {privacy}": (
        "Tenho 14 anos ou mais e aceito os {terms} e a {privacy}"
    ),
    "Tick the box to accept the Terms and confirm your age": (
        "Marque a caixa para aceitar os Termos e confirmar a sua idade"
    ),
    "Etymology": "Etimologia",
    "The spiral's meaning, and the colors it's drawn in.": ("O significado da espiral e as cores em que é desenhada."),
    (
        '"Renar" is built from ren (journey, the course of a life) and -ar (vessel, the thing that holds and endures).'
    ): '"Renar" é formado por ren (jornada, o percurso de uma vida) e -ar (vaso, aquilo que contém e perdura).',
    "ren: journey": "ren: jornada",
    (
        "From a root for flowing and running its course, the same one behind old Celtic river names such as "
        "the Rhine (Gaulish Rēnos): a life, like a current, moves on and doesn't repeat itself."
    ): (
        "De uma raiz que significa fluir e seguir o seu curso, a mesma dos antigos nomes celtas de rios "
        "como o Reno (em gaulês, Rēnos): uma vida, como uma corrente, avança e não se repete."
    ),
    "-ar: vessel": "-ar: vaso",
    (
        'A Latin suffix still alive in Galician, the one in pomar (orchard, "place of apples") and fogar '
        '(hearth, "place of fire"): a small ending that turns a thing into the place where it gathers and '
        "stays."
    ): (
        'Um sufixo latino ainda vivo no galego, o de pomar ("lugar de maçãs") e fogar ("lugar do lume"): '
        "uma pequena terminação que transforma uma coisa no lugar onde se reúne e permanece."
    ),
    "Pronunciation": "Pronúncia",
    "REN-ar, /ˈre.nar/, with a rolled r, as in Galician.": "REN-ar, /ˈre.nar/, com um erre vibrante, como em galego.",
    (
        "It names two things at once: the journey itself, the continuous thread of a life, with every book, film, "
        "city and encounter along it; and the vessel that keeps it, the record without which the journey would leave "
        "no trace."
    ): (
        "Nomeia duas coisas ao mesmo tempo: a própria jornada, o fio contínuo de uma vida, com cada livro, "
        "filme, cidade e encontro ao longo dela; e o vaso que a guarda, o registo sem o qual a jornada não "
        "deixaria rasto."
    ),
    (
        "Renar isn't an attested historical word. It's built to sound like one, inspired by the phonology of ancient "
        "Gallaecian and Proto-Celtic, the same way many enduring names are: a coherent invented history, not a claim "
        "to authenticity."
    ): (
        "Renar não é uma palavra historicamente atestada. Foi construída para soar como tal, inspirada na "
        "fonologia do galaico antigo e do protocelta, da mesma forma que muitos nomes duradouros: uma "
        "história inventada coerente, não uma reivindicação de autenticidade."
    ),
    "The mark": "A marca",
    (
        "Every life shares the same few things: a point where it starts, a line, and two rings around them. "
        "Everything else is personal: where the point sits, how big the circle is, how far apart the rings "
        "are, how thick the line runs and which way it goes. This mark is one life drawn that way."
    ): (
        "Todas as vidas partilham as mesmas poucas coisas: um ponto onde começam, uma linha e dois anéis à "
        "volta. Tudo o resto é pessoal: onde fica o ponto, o tamanho do círculo, a distância entre os anéis, "
        "a espessura da linha e o caminho que segue. Esta marca é uma vida desenhada assim."
    ),
    "The point: the start": "O ponto: o começo",
    (
        "You, at birth. It's also the vessel: it goes with you and carries your record, whether that's an "
        "app, a diary or only memory. It can sit at the centre or nearer one edge, so some roads ahead are "
        "longer than others."
    ): (
        "A pessoa, ao nascer. É também o vaso: acompanha-a e guarda o seu registo, seja uma app, um diário "
        "ou só a memória. Pode estar no centro ou mais perto de uma margem, por isso alguns caminhos pela "
        "frente são mais longos do que outros."
    ),
    "The line: ren": "A linha: ren",
    (
        "Your life. It thins as it goes, like a crayon wearing down, because time is being spent; how thick "
        "it starts and how fast it thins differ for everyone. Some lines run straight from start to end; "
        "others loop and spiral, living more in the same time. The finished line is the renar: the log of a "
        "life."
    ): (
        "A sua vida. Vai ficando mais fina, como um lápis de cera que se gasta, porque o tempo se vai "
        "gastando; a espessura com que começa e a rapidez com que afina são diferentes para cada um. Umas "
        "linhas vão a direito do começo ao fim; outras dão voltas em espiral e vivem mais no mesmo tempo. A "
        "linha acabada é o renar: o registo de uma vida."
    ),
    "The rings: the end": "Os anéis: o fim",
    (
        "Reaching the inner ring is when the end is marked. The gap after it is extra time, like stoppage "
        "time in a match: some lives end right at the first ring, others get a few more minutes, but every "
        "line ends before the second. Past it lies the otherworld."
    ): (
        "Chegar ao anel de dentro é quando o fim fica marcado. O espaço que vem depois é tempo extra, como "
        "os descontos num jogo: umas vidas acabam logo no primeiro anel, outras ganham mais uns minutos, "
        "mas toda a linha acaba antes do segundo. Para lá dele fica o Outro Mundo."
    ),
    (
        "The spiral and its ring take their shape from the cup-and-ring carvings "
        "left across Atlantic Galicia in the Bronze Age, and from the old "
        "tradition of giving a seal or coin die a fixed boundary to live inside."
    ): (
        "A espiral e o seu anel inspiram-se nas gravuras de covinhas e anéis deixadas pela Galiza atlântica "
        "na Idade do Bronze, e na velha tradição de dar a um selo ou cunho de moeda um limite fixo onde viver."
    ),
    (
        "The rings are the threshold of the otherworld of Celtic and Galician lore, which the dead reach by "
        "a crossing, much as Charon ferried them in Greek myth. Galicia still says that whoever doesn't go "
        "to San Andrés de Teixido alive goes there dead."
    ): (
        "Os anéis são o limiar do Outro Mundo da tradição celta e galega, aonde os mortos chegam por uma "
        "travessia, como na barca de Caronte do mito grego. Na Galiza ainda se diz que a San Andrés de "
        "Teixido vai de morto quem não foi de vivo."
    ),
    "The palette": "A paleta",
    (
        "Granite and weathered bronze rather than terracotta and cream: colors worn by permanence, not warmed by "
        "nostalgia."
    ): (
        "Granito e bronze envelhecido em vez de terracota e creme: cores gastas pela permanência, não "
        "aquecidas pela nostalgia."
    ),
    "Slate ink": "Tinta de ardósia",
    "The mark and the type.": "A marca e as letras.",
    "Patina": "Pátina",
    "The single accent color, used once per view.": "A única cor de destaque, usada uma vez por ecrã.",
    "Bronze": "Bronze",
    "Reserved for the point where the line starts.": "Reservado para o ponto onde começa a linha.",
    "Stone": "Pedra",
    "The ground the mark rests on.": "O fundo sobre o qual a marca repousa.",
    "On dark": "Sobre escuro",
    "On light": "Sobre claro",
    "Loading more…": "A carregar mais…",
    "End of the list": "Fim da lista",
    # custom themes
    "Custom themes": "Temas personalizados",
    "Build your own theme with Premium": "Crie o seu próprio tema com o Premium",
    "New custom theme": "Novo tema personalizado",
    "New theme": "Novo tema",
    "No custom themes yet.": "Ainda não tem temas personalizados.",
    "Building new custom themes is a Premium feature. Existing ones still apply.": (
        "Criar novos temas personalizados é uma funcionalidade premium. Os que já existem continuam a poder "
        "ser aplicados."
    ),
    "Apply": "Aplicar",
    'Using "{label}"': 'A usar "{label}"',
    "Switch back": "Voltar ao anterior",
    "Share": "Partilhar",
    "Share season": "Partilhar temporada",
    'Share "{label}"': 'Partilhar "{label}"',
    "Anyone can import this code to get an identical theme.": (
        "Qualquer pessoa pode importar este código para obter um tema idêntico."
    ),
    "Copy code": "Copiar código",
    "Copied to clipboard": "Copiado para a área de transferência",
    "Download .json": "Transferir .json",
    "Delete this theme?": "Eliminar este tema?",
    "Could not delete this theme": "Não foi possível eliminar este tema",
    "Could not import this theme": "Não foi possível importar este tema",
    "Could not save this theme": "Não foi possível guardar este tema",
    "Could not switch back": "Não foi possível voltar ao tema anterior",
    "Import a theme": "Importar um tema",
    "Paste a theme code": "Cole um código de tema",
    "Import code": "Importar código",
    "Pick .json file": "Escolher ficheiro .json",
    "or": "ou",
    "Paste from clipboard": "Colar da área de transferência",
    "Paste a code someone shared with you, or pick an exported .json file.": (
        "Cole um código que alguém partilhou consigo ou escolha um ficheiro .json exportado."
    ),
    "Ready to import": "Pronto para importar",
    "Untitled theme": "Tema sem nome",
    "That doesn't look like a valid theme code": "Isso não parece um código de tema válido",
    "That doesn't look like a valid theme file": "Isso não parece um ficheiro de tema válido",
    "Theme imported": "Tema importado",
    "Theme saved": "Tema guardado",
    "Could not apply this theme": "Não foi possível aplicar este tema",
    "Saved, but could not refresh the live theme": "Guardado, mas não foi possível atualizar o tema ativo",
    "Name": "Nome",
    "Dark": "Escuro",
    "Fix the seed color first": "Corrija primeiro a cor base",
    "Left unset, an accent falls back to the default theme's.": (
        "Se não for definida, uma cor de destaque usa a do tema predefinido."
    ),
    "Primary": "Primária",
    "Secondary": "Secundária",
    "Tertiary": "Terciária",
    "Error": "Erro",
    "Theme colors (optional)": "Cores do tema (opcional)",
    "Left unset, these come from the base color automatically.": (
        "Se não forem definidas, derivam automaticamente da cor base."
    ),
    "Sample text on this theme.": "Texto de exemplo neste tema.",
    "Save theme": "Guardar tema",
    "Required": "Obrigatório",
    "Building custom themes is a Premium feature.": "Criar temas personalizados é uma funcionalidade premium.",
    "Or enter a custom hex color": "Ou introduza uma cor hexadecimal personalizada",
    "Edit theme": "Editar tema",
    "Base color": "Cor base",
    "Sets the whole look: every other color in the app is derived from this one.": (
        "Define todo o visual: todas as outras cores da app derivam desta."
    ),
    "More colors": "Mais cores",
    "Quick picks": "Escolhas rápidas",
    "Fine-tune colors (optional)": "Ajustar cores (opcional)",
    "Medals & stats": "Medalhas e estatísticas",
    "Stats highlight": "Destaque de estatísticas",
    "Library status colors": "Cores dos estados na Biblioteca",
    "Clear": "Limpar",
    "Must be 6 hex digits": "Deve ter 6 dígitos hexadecimais",
    # share
    "Could not create share image": "Não foi possível criar a imagem para partilhar",
    "Copied share image to clipboard": "Imagem para partilhar copiada para a área de transferência",
    "Sharing images isn't supported on this device": "A partilha de imagens não está disponível neste dispositivo",
    "Film": "Filme",
    "TV Show": "Série",
    # per-rewatch rating history dialog
    "Rating history": "Histórico de classificações",
    "Unrated": "Sem classificação",
    "Could not load rating history": "Não foi possível carregar o histórico de classificações",
    "Could not save rating. Please try again.": "Não foi possível guardar a classificação. Tente novamente.",
    "Something went wrong": "Algo correu mal",
    "The server is busy, please try again": "O servidor está ocupado. Tente novamente",
    "Your session has ended. Please try again.": "A sua sessão terminou. Tente novamente.",
    "{version} · build {build} · {channel}": "{version} · compilação {build} · {channel}",
    "The server returned an error (HTTP {status}). Please try again.": (
        "O servidor devolveu um erro (HTTP {status}). Tente novamente."
    ),
    "Connection lost, retrying…": "Ligação perdida, a tentar novamente…",
    "Could not load seasons {seasons} to check earlier episodes. Try again.": (
        "Não foi possível carregar as temporadas {seasons} para verificar os episódios anteriores. Tente novamente."
    ),
    "This item couldn't be shown": "Este item não pôde ser mostrado",
    "Couldn't load more. Tap to retry": "Não foi possível carregar mais. Toque para tentar novamente",
    # Profile → About: build, licenses and links
    "Made by Breren": "Feito por Breren",
    "Third-party licenses": "Licenças de terceiros",
    "Report a problem": "Comunicar um problema",
    "Every package in the app, with its license": "Todos os pacotes da app, com a respetiva licença",
    "License": "Licença",
    "App code (Python)": "Código da app (Python)",
    "Engine and plugins (Flutter/Dart)": "Motor e extensões (Flutter/Dart)",
    "Could not load the license text.": "Não foi possível carregar o texto da licença.",
    "Unknown": "Desconhecida",
    "Sideloaded APK": "APK instalado manualmente",
    "Google Play": "Google Play",
    "Web": "Web",
    "Built from source": "Compilado a partir do código",
    # when something was watched (item 52)
    "Watched {moment}": "Visto a {moment}",
    "Add the date you watched it": "Adicione a data em que o viu",
    "Change the date": "Alterar a data",
    "That moment hasn't come yet": "Esse momento ainda não chegou",
    "Could not change the date. Please try again.": "Não foi possível alterar a data. Tente novamente.",
    # where something was watched (item 53)
    "Where?": "Onde?",
    "Cinema": "Cinema",
    "TV": "TV",
    "Disc": "Disco",
    "File": "Ficheiro",
    "Other": "Outro",
    "Streaming": "Streaming",
    "Where you watched it": "Onde o viu",
    "Screen": "Ecrã",
    "Platform": "Plataforma",
    "Computer": "Computador",
    "Tablet": "Tablet",
    "Phone": "Telemóvel",
    "Pirated": "Pirata",
    "TV channel": "Canal de TV",
    "Search platforms": "Pesquisar plataformas",
    "1 vote": "1 voto",
    "{count} votes": "{count} votos",
    "Could not load the services": "Não foi possível carregar os serviços",
    "Could not save where you watched it. Please try again.": "Não foi possível guardar onde o viu. Tente novamente.",
    # error details the server sends (i18n/server_details.py)
    "That file is too large to import.": "O ficheiro é demasiado grande para importar.",
    "Another import is still running. Try again when it has finished.": (
        "Ainda há uma importação em curso. Tente novamente quando terminar."
    ),
    "There is no rewatch to undo.": "Não há nenhuma repetição para desfazer.",
    "Films and books have no seasons or episodes.": "Filmes e livros não têm temporadas nem episódios.",
    "This title is already in your library. Refresh and try again.": (
        "Este título já está na sua biblioteca. Atualize e tente novamente."
    ),
    "This file is damaged and can't be read.": "Este ficheiro está danificado e não pode ser lido.",
    "This file is damaged: it holds the same file twice.": (
        "Este ficheiro está danificado: contém duas vezes o mesmo ficheiro."
    ),
    (
        "You already have {title} in your library under that catalog match. Remove one of the two "
        "duplicate entries instead."
    ): (
        "Já tem {title} na sua biblioteca com essa correspondência do catálogo. Em vez disso, remova uma das "
        "duas entradas duplicadas."
    ),
    "That was deleted meanwhile.": "Isso foi eliminado entretanto.",
    "Temporary server error, please retry": ("Erro temporário do servidor. Tente novamente."),
    "A value in the request is out of range or otherwise unstorable for its field": (
        "Um valor do pedido está fora do intervalo ou não pode ser guardado no seu campo."
    ),
    "`from` must not be after `to`": "`from` não pode ser posterior a `to`",
    "A show needs a season and an episode": "Uma série precisa de uma temporada e de um episódio",
    "Admin panel not configured: grant an account a role with `uv run admin-grant <username> admin`": (
        "O painel de administração não está configurado: atribua uma função a uma conta com `uv run "
        "admin-grant <username> admin`"
    ),
    "Already verified": "Já está verificada",
    "An export is already in progress": "Já há uma exportação em curso",
    "Could not read that image file": "Não foi possível ler esse ficheiro de imagem",
    "Current password is incorrect": "A palavra-passe atual não está correta",
    "Email already confirmed": "O email já está confirmado",
    "Your email is already confirmed. Change it from your profile": (
        "O email já está confirmado. Altere-o a partir do seu perfil"
    ),
    "Email already taken": "Esse email já está em uso",
    "Entry is already linked to a catalog title": "A entrada já está ligada a um título do catálogo",
    "That file is too large (over {mb} MB)": "O ficheiro é demasiado grande (mais de {mb} MB)",
    "Incorrect username or password": "Nome de utilizador ou palavra-passe incorretos",
    "Invalid admin API token": "O token da API de administração não é válido",
    "Invalid or expired token": "Token inválido ou expirado",
    "item_ids must contain every item in this list exactly once": (
        "item_ids tem de conter cada elemento desta lista exatamente uma vez"
    ),
    "Mark this episode watched before rewatching it": "Marque este episódio como visto antes de o repetir",
    "Mark this title as finished before rewatching it": "Marque este título como terminado antes de o repetir",
    "No export ready for this account": "Não há nenhuma exportação pronta para esta conta",
    "No ranking metrics configured": "Não há métricas de ranking configuradas",
    "Not authenticated": "Não iniciou sessão",
    "Not found": "Não encontrado",
    "Not on the reviewer whitelist": "Não está na lista de críticos",
    "Only a TV show has episodes": "Só as séries têm episódios",
    "Only a TV show has seasons": "Só as séries têm temporadas",
    "Parent comment is not in this thread": "O comentário a que responde não está nesta conversa",
    "Parent comment not found": "Não foi encontrado o comentário a que responde",
    "Premium required for background image": "Precisa do Premium para a imagem de fundo",
    "Premium subscription required": "Precisa de uma subscrição Premium",
    "Profile style is currently disabled": "O estilo do perfil está desativado de momento",
    "Ranking is currently disabled": "O ranking está desativado de momento",
    "This premium feature is currently disabled": "Esta funcionalidade premium está desativada de momento",
    "Reply nesting limit reached": "Chegou ao limite de respostas encadeadas",
    "Request body too large": "O pedido é demasiado grande",
    "Rewatch event not found": "Repetição não encontrada",
    "season and episode must be given together": "A temporada e o episódio têm de ser dados juntos",
    "Session expired": "A sessão expirou",
    "Session expired. Reload the register page": "A sessão expirou. Recarregue a página de registo",
    "Streaming services are unavailable right now": "Os serviços de streaming não estão disponíveis de momento",
    "That image is too large": "Essa imagem é demasiado grande",
    "That title was just linked by another request. Refresh and try again": (
        "Outro pedido acabou de ligar esse título. Recarregue e tente novamente"
    ),
    "This account has been banned": "Esta conta foi banida",
    "This account is suspended": "Esta conta está suspensa",
    "Title already in this list": "O título já está nesta lista",
    "Too many failed sign-in attempts. Please try again later.": (
        "Demasiadas tentativas de início de sessão falhadas. Tente novamente mais tarde."
    ),
    "Too many imports running right now. Please try again shortly.": (
        "Há demasiadas importações em curso de momento. Tente novamente em breve."
    ),
    "The import could not be started. Please try again shortly.": (
        "Não foi possível iniciar a importação. Tente novamente em breve."
    ),
    "Too many new images": "Demasiadas imagens novas",
    "No book with that ISBN": "Não há nenhum livro com esse ISBN",
    "That edition belongs to another book": "Essa edição pertence a outro livro",
    "Not a valid ISBN": "Não é um ISBN válido",
    "Too many open event streams": "Há demasiadas ligações de eventos abertas",
    "Too many resend requests. Please wait before trying again.": (
        "Demasiados pedidos de reenvio. Aguarde antes de tentar novamente."
    ),
    "Turnstile is not configured": "O Turnstile não está configurado",
    "Unknown confirmation purpose": "Motivo de confirmação desconhecido",
    "Unrecognized export file": "Ficheiro de exportação não reconhecido",
    "User not found": "Utilizador não encontrado",
    "Username already taken": "Esse nome de utilizador já está em uso",
    "Checking…": "A verificar…",
    "Available": "Disponível",
    "Taken": "Já está em uso",
    "Username must not contain @": "O nome de utilizador não pode conter @",
    "Username must not contain invisible or control characters": (
        "O nome de utilizador não pode conter caracteres invisíveis ou de controlo"
    ),
    "Username must not mix alphabets, such as Latin with Cyrillic or Greek": (
        "O nome de utilizador não pode misturar alfabetos, como o latino com o cirílico ou o grego"
    ),
    "Verification requests are currently disabled": "Os pedidos de verificação estão desativados de momento",
    "Watch every aired episode of this season before rating it": (
        "Veja todos os episódios emitidos desta temporada antes de a classificar"
    ),
    "You already reviewed this title. Edit your existing review instead": (
        "Já fez uma crítica a este título. Edite a que já tem"
    ),
    "You already saved this title": "Já guardou este título",
    "You can't block yourself": "Não se pode bloquear a si próprio",
    "You can't report your own comment": "Não pode denunciar o seu próprio comentário",
    "You can't report your own review": "Não pode denunciar a sua própria crítica",
    "You can't report yourself": "Não se pode denunciar a si próprio",
    "You cannot follow yourself": "Não se pode seguir a si próprio",
    "e.g. https://api.example.org": "p. ex. https://api.example.org",
    "Use an https:// address": "Use um endereço https://",
    "An older copy of Renar is installed in {folder}.": "Há uma cópia mais antiga do Renar instalada em {folder}.",
    "Remove the old copy": "Remover a cópia antiga",
    "The old copy in {folder} was removed.": "A cópia antiga em {folder} foi removida.",
    "No permission to remove the old copy, so nothing changed.": (
        "Sem permissão para remover a cópia antiga, por isso nada mudou."
    ),
    "The old copy's uninstaller stopped, so it wasn't removed.": (
        "O desinstalador da cópia antiga parou, por isso não foi removida."
    ),
    "The old copy is already gone.": "A cópia antiga já não existe.",
    "Couldn't start the old copy's uninstaller, so nothing changed.": (
        "Não foi possível iniciar o desinstalador da cópia antiga, por isso nada mudou."
    ),
    "Renar {version} was not installed": "O Renar {version} não foi instalado",
    "The update wasn't installed, so Renar is unchanged. Get the new version from the releases page.": (
        "A atualização não foi instalada, por isso o Renar não mudou. Obtenha a nova versão na página de lançamentos."
    ),
    "Releases": "Lançamentos",
    # TODO 78: renar-backend's catalog, title and export texts
    "The book catalog is unavailable": "O catálogo de livros está indisponível",
    "The film catalog is unavailable": "O catálogo de filmes e séries está indisponível",
    "The film catalog is not configured": "O catálogo de filmes e séries não está configurado",
    "The image catalog is unavailable": "O catálogo de imagens está indisponível",
    "Adaptations are unavailable right now": "As adaptações não estão disponíveis de momento",
    "Not a catalog picture": "Não é uma imagem do catálogo",
    "That title is not a catalog match for this entry": (
        "Esse título não é uma correspondência do catálogo para esta entrada"
    ),
    "Only a book has editions": "Só um livro tem edições",
    "Only a series has seasons": "Só uma série tem temporadas",
    "Only a series has stills": "Só uma série tem imagens de episódios",
    "A book has no credits": "Um livro não tem créditos",
    "That title is of another media type": "Esse título é de outro tipo de conteúdo",
    "Provide title_id, or media_type and title": (
        "Indique um título ou o seu identificador, ou o tipo de conteúdo e o título"
    ),
    "This export is from an older version of Renar and can't be imported": (
        "Esta exportação é de uma versão anterior do Renar e não pode ser importada"
    ),
    # server answers, and singular forms of counted lines
    "You must accept the Terms of Service": "Tem de aceitar os Termos de Serviço",
    "We couldn't verify that you're human. Please "
    "try again": "Não foi possível verificar que não é um robô. Tente novamente",
    "An invite code is required to register": "Precisa de um código de convite para se registar",
    "Invalid invite code": "O código de convite não é válido",
    "Invite code has expired": "O código de convite expirou",
    "Invite code has been fully used": "O código de convite já esgotou as utilizações",
    "Username or email already taken": "Esse nome de utilizador ou email já está em uso",
    "No confirmation is pending": "Não há nenhuma confirmação pendente",
    "That code has expired. Request a new one": "O código expirou. Peça um novo",
    "Too many attempts. Request a new code": "Demasiadas tentativas. Peça um novo código",
    "Incorrect code": "Código incorreto",
    "Premium required for this theme": "Precisa do Premium para este tema",
    "Premium required for this progress style": "Precisa do Premium para este estilo de progresso",
    "Premium required for this episode label style": "Precisa do Premium para este estilo de etiqueta de episódio",
    "A book has no seasons": "Um livro não tem temporadas",
    "A book has no artwork": "Um livro não tem imagens",
    "A book has no stills": "Um livro não tem imagens de episódios",
    "That date is before 1900": "Essa data é anterior a 1900",
    "That date is in the future": "Essa data está no futuro",
    "A rewatch can't be before the first watch": "Uma repetição não pode ser anterior à primeira visualização",
    "The first watch can't be after a rewatch": "A primeira visualização não pode ser posterior a uma repetição",
    "Too many requests. Please wait a moment and try again.": (
        "Demasiados pedidos. Aguarde um momento e tente novamente."
    ),
    "A list holds at most {max} titles": "Uma lista tem no máximo {max} títulos",
    "S{season}E{episode} has not aired yet (air date: {date})": (
        "T{season}E{episode} ainda não foi emitido (data de emissão: {date})"
    ),
    "You already have a ready export. You can request a new one later.": (
        "Já tem uma exportação pronta. Pode pedir outra mais tarde."
    ),
    "This looks like a {found} export, not {claimed}.": "Isto parece uma exportação de {found}, não de {claimed}.",
    "This account will be permanently deleted in 1 day.": "Esta conta será eliminada definitivamente dentro de um dia.",
    "Camera access was refused. Allow it in the system settings, or type the ISBN.": (
        "O acesso à câmara foi recusado. Permita-o nas definições do sistema ou escreva o ISBN."
    ),
    "Books, their editions and covers come from Open Library, run by the Internet Archive.": (
        "Os livros, as suas edições e as capas vêm da Open Library, do Internet Archive."
    ),
    "Which films and series are based on which books comes from Wikidata.": (
        "A informação sobre que filmes e séries se baseiam em que livros vem da Wikidata."
    ),
    "ren: journey · -ar: vessel": "ren: jornada · -ar: vaso",
    "Could not refresh the list": "Não foi possível atualizar a lista",
    "The password must have at least {n} characters": "A palavra-passe deve ter pelo menos {n} caracteres",
    "That password is too long": "Essa palavra-passe é demasiado longa",
    "The username must have at least {n} characters": "O nome de utilizador deve ter pelo menos {n} caracteres",
    "The username must have at most {n} characters": "O nome de utilizador pode ter no máximo {n} caracteres",
    "Notes can have at most {n} characters": "As notas podem ter no máximo {n} caracteres",
    "That e-mail address is not valid": "Esse endereço de email não é válido",
    "Could not unmark season(s) {seasons}. Please try again": (
        "Não foi possível desmarcar a(s) temporada(s) {seasons}. Tente novamente"
    ),
    # why an import is refused or stopped
    "This file has too many titles to import: 100,000 is the most.": (
        "Este ficheiro tem demasiados títulos para importar: o máximo são 100 000."
    ),
    "This file has too many comments to import: 20,000 is the most.": (
        "Este ficheiro tem demasiados comentários para importar: o máximo são 20 000."
    ),
    "The import took too long and was stopped. What it had imported by then is kept.": (
        "A importação demorou demasiado e foi interrompida. O que já tinha sido importado mantém-se."
    ),
    "The upload took too long. Please try again on a faster connection.": (
        "O carregamento demorou demasiado. Tente novamente com uma ligação mais rápida."
    ),
    "This account no longer exists.": "Esta conta já não existe.",
    "The server restarted during the import. Please start it again.": (
        "O servidor reiniciou durante a importação. Comece-a de novo."
    ),
}

ES = {
    "That file is empty": "Ese archivo está vacío",
    "{eps}/{total} episode · {pct}%": "{eps}/{total} episodio · {pct}%",
    "That was the last episode known so far": "Ese era el último episodio conocido hasta ahora",
    # library
    "Refresh": "Recargar",
    # days of the week
    "Monday": "lunes",
    "Tuesday": "martes",
    "Wednesday": "miércoles",
    "Thursday": "jueves",
    "Friday": "viernes",
    "Saturday": "sábado",
    "Sunday": "domingo",
    "Mon": "lun",
    "Tue": "mar",
    "Wed": "mié",
    "Thu": "jue",
    "Fri": "vie",
    "Sat": "sáb",
    "Sun": "dom",
    # lists and notifications
    "Delete all notifications?": "¿Eliminar todas las notificaciones?",
    "Move up": "Subir",
    "Move down": "Bajar",
    # comments and menus
    "Delete this comment?": "¿Eliminar este comentario?",
    "Delete your review?": "¿Eliminar tu reseña?",
    "This can't be undone.": "Esto no se puede deshacer.",
    "More options": "Más opciones",
    # stats
    "Total watch time": "Tiempo total de visionado",
    # confirmations and title screen
    "Unmark the whole season?": "¿Desmarcar toda la temporada?",
    "Unmark the whole show?": "¿Desmarcar toda la serie?",
    "Its episodes lose their watch dates, ratings and rewatches.": (
        "Sus episodios pierden las fechas de visionado, las valoraciones y las repeticiones."
    ),
    "Unmark": "Desmarcar",
    "{n} min": "{n} min",
    "~{n} min/ep": "~{n} min/ep.",
    # rewatch history
    "Remove this rewatch?": "¿Eliminar esta repetición?",
    # episode screen
    "Could not load what you have watched": "No se pudo cargar lo que ya has visto",
    # sign-up verification
    "Try again": "Reintentar",
    "The verification took too long": "La verificación ha tardado demasiado",
    # reviews
    "Could not load reviews": "No se pudieron cargar las reseñas",
    "Edit review": "Editar reseña",
    "No reviews yet": "Aún no hay reseñas",
    "Reviews": "Reseñas",
    "Review": "Reseña",
    "Write a review": "Escribir una reseña",
    "Write your review…": "Escribe tu reseña…",
    # custom lists
    "1 title": "1 título",
    "Add to list": "Añadir a la lista",
    "Add to list…": "Añadir a la lista…",
    'Added to "{name}"': 'Añadido a "{name}"',
    "Could not load list": "No se pudo cargar la lista",
    "Could not load lists": "No se pudieron cargar las listas",
    "Delete list?": "¿Eliminar lista?",
    "List": "Lista",
    "My Lists": "Mis listas",
    "Name is required": "El nombre es obligatorio",
    "New list": "Nueva lista",
    "New list…": "Nueva lista…",
    "No lists yet": "Aún no hay listas",
    "Rename": "Renombrar",
    "Rename list": "Renombrar lista",
    "This list is empty": "Esta lista está vacía",
    'This removes "{name}". The titles in it stay in your library.': (
        'Esto elimina "{name}". Los títulos de la lista siguen en tu biblioteca.'
    ),
    "Your custom collections of titles": "Tus colecciones personalizadas de títulos",
    "{n} titles": "{n} títulos",
    # navigation
    "Library": "Biblioteca",
    "Explore": "Explorar",
    "Upcoming": "Próximos",
    "Stats": "Estadísticas",
    "Profile": "Perfil",
    # auth
    "Username or email": "Nombre de usuario o correo",
    "Password": "Contraseña",
    "Server": "Servidor",
    "e.g. http://192.168.0.50:8000 from your phone": "p. ej. http://192.168.0.50:8000 desde tu móvil",
    "Fill in both fields": "Rellena ambos campos",
    "Cannot reach {url}. Check the server address": (
        "No se puede conectar con {url}. Comprueba la dirección del servidor"
    ),
    "Your films, shows & books in one place": "Tus películas, series y libros en un solo lugar",
    "Log in": "Iniciar sesión",
    "No account? Register": "¿No tienes cuenta? Regístrate",
    "{n} more taps to reveal server settings": "{n} toques más para mostrar la configuración del servidor",
    "{n} more tap to reveal server settings": "{n} toque más para mostrar la configuración del servidor",
    "{n} more taps to hide server settings": "{n} toques más para ocultar la configuración del servidor",
    "{n} more tap to hide server settings": "{n} toque más para ocultar la configuración del servidor",
    "Username": "Nombre de usuario",
    "Email": "Correo electrónico",
    "Password (min 8 chars)": "Contraseña (mín. 8 caracteres)",
    "Invite code": "Código de invitación",
    "Registration is currently closed": "El registro está cerrado en este momento",
    "Fill in all fields": "Rellena todos los campos",
    "Verifying you're human…": "Verificando que no eres un robot…",
    "Verified: you're human": "Verificado: no eres un robot",
    "Open verification": "Abrir verificación",
    "Complete verification in the browser tab that just opened": (
        "Completa la verificación en la pestaña del navegador que se acaba de abrir"
    ),
    "Success!": "¡Listo!",
    "Verification not complete. Try again": "Verificación incompleta. Inténtalo de nuevo",
    "Cannot reach server. Is the backend running?": (
        "No se puede conectar con el servidor. ¿Está funcionando el backend?"
    ),
    "Too many attempts. Please wait a moment and try again": (
        "Demasiados intentos. Espera un momento y vuelve a intentarlo"
    ),
    "Access blocked. Contact support if this persists": "Acceso bloqueado. Contacta con soporte si esto persiste",
    "Create account": "Crear cuenta",
    "Register": "Registrarse",
    "Back to login": "Volver al inicio de sesión",
    "Wrong authenticator code": "Código del autenticador incorrecto",
    "An authenticator is already on for this account": "Esta cuenta ya tiene un autenticador activado",
    "Start the authenticator set-up again": "Empieza de nuevo la configuración del autenticador",
    "An account with a role must keep its authenticator": "Una cuenta con un rol debe mantener su autenticador",
    "This account has no authenticator": "Esta cuenta no tiene autenticador",
    "Recovery codes": "Códigos de recuperación",
    (
        "Each of these codes signs you in once if you lose your authenticator. Keep them somewhere safe: they are "
        "shown only now."
    ): (
        "Cada uno de estos códigos te permite entrar una vez si pierdes el autenticador. Guárdalos en un lugar "
        "seguro: solo se muestran ahora."
    ),
    "Copy": "Copiar",
    "I saved them": "Ya los guardé",
    "Turn on": "Activar",
    "Code": "Código",
    "Scan this QR code with your authenticator app, or type the key into it, then enter the 6-digit code it shows.": (
        "Escanea este código QR con tu app de autenticación, o escribe en ella la clave, y luego introduce el código "
        "de 6 dígitos que muestra."
    ),
    "Sign in": "Entrar",
    "Enter the 6-digit code from your authenticator app, or one of your recovery codes.": (
        "Introduce el código de 6 dígitos de tu app de autenticación, o uno de tus códigos de recuperación."
    ),
    "Authenticator code": "Código del autenticador",
    "Set up an authenticator": "Configura un autenticador",
    "Your account needs an authenticator before it can sign in.": (
        "Tu cuenta necesita un autenticador para poder entrar."
    ),
    "This sign-in has expired; sign in again": "Este inicio de sesión ha caducado; vuelve a entrar",
    "Authenticator: off": "Autenticador: desactivado",
    "Authenticator: on": "Autenticador: activado",
    "Enter your password to set up an authenticator.": "Introduce tu contraseña para configurar un autenticador.",
    "Enter your current password": "Introduce tu contraseña actual",
    "Turn it on and signing in asks for a code from your authenticator app after the password.": (
        "Actívalo y al entrar se pedirá un código de tu app de autenticación después de la contraseña."
    ),
    "New recovery codes": "Nuevos códigos de recuperación",
    "Your account needs it, so it can't be turned off.": "Tu cuenta lo necesita, así que no se puede desactivar.",
    "Turn off": "Desactivar",
    "Enter a current code from your authenticator app": "Introduce un código actual de tu app de autenticación",
    "{n} recovery codes left": "Quedan {n} códigos de recuperación",
    "1 recovery code left": "Queda 1 código de recuperación",
    "Security": "Seguridad",
    "Ask for a code from an authenticator app when signing in": "Pedir un código de una app de autenticación al entrar",
    "Back": "Atrás",
    "Please log in again to continue.": "Inicia sesión de nuevo para continuar.",
    "6-digit code": "Código de 6 dígitos",
    "We sent a confirmation code to your email.": "Te hemos enviado un código de confirmación a tu correo.",
    "Enter the 6-digit code": "Introduce el código de 6 dígitos",
    "Now check your new email address for another code.": "Ahora busca otro código en tu nuevo correo.",
    "A new code was sent to your new email address": "Se ha enviado un nuevo código a tu nuevo correo electrónico",
    "Your email is changed. Log in with the new one.": "Tu correo ya está cambiado. Inicia sesión con el nuevo.",
    "A new code has been sent": "Se ha enviado un nuevo código",
    "Resend code": "Reenviar código",
    "Resend code ({seconds}s)": "Reenviar código ({seconds}s)",
    "Wait {seconds}s to resend": "Espera {seconds}s para reenviar",
    "Send code": "Enviar código",
    "Not {username}? Sign out": "¿No eres {username}? Cerrar sesión",
    "Confirm your email": "Confirma tu correo",
    "Confirm": "Confirmar",
    "We sent a code to {email}": "Te hemos enviado un código a {email}",
    "This code is no longer valid. Send a new one below.": (
        "Este código ya no es válido. Envía uno nuevo a continuación."
    ),
    "Request a new code below to confirm your email.": (
        "Solicita un nuevo código a continuación para confirmar tu correo electrónico."
    ),
    "Wrong email? Edit": "¿Correo incorrecto? Editar",
    "Edit email address": "Editar dirección de correo",
    "Enter an email address": "Introduce una dirección de correo",
    "Your account has been created and you can already log in, but you have {days} days to confirm your email. "
    "After that you won't be able to log in until you confirm, and an unconfirmed account is deleted after "
    "{cleanup_days} days.": (
        "Tu cuenta se ha creado y ya puedes iniciar sesión, pero tienes {days} días para confirmar "
        "tu correo. Después de eso no podrás iniciar sesión hasta que lo confirmes, y una cuenta sin "
        "confirmar se elimina pasados {cleanup_days} días."
    ),
    "You have {days} days left to confirm your email, or you won't be able to log in. Unconfirmed "
    "accounts are deleted after {cleanup_days} days.": (
        "Te quedan {days} días para confirmar tu correo, o no podrás iniciar sesión. Las cuentas sin "
        "confirmar se eliminan pasados {cleanup_days} días."
    ),
    "Your account exists, but the {days}-day grace period to confirm your email has passed, so you "
    "can't log in until you confirm it. Unconfirmed accounts are deleted after {cleanup_days} days.": (
        "Tu cuenta existe, pero el período de gracia de {days} días para confirmar tu correo ya ha "
        "pasado, así que no puedes iniciar sesión hasta que lo confirmes. Las cuentas sin confirmar se "
        "eliminan pasados {cleanup_days} días."
    ),
    "Your email doesn't have to be confirmed. You can verify it here anytime, but there's no obligation to.": (
        "Tu correo no necesita confirmación. Puedes verificarlo aquí cuando quieras, pero no hay ninguna obligación "
        "de hacerlo."
    ),
    "Verify email": "Verificar correo",
    "Account deletion pending": "Eliminación de cuenta pendiente",
    "Account scheduled for deletion. You can cancel any time before then": (
        "La eliminación de la cuenta está programada. Puedes cancelarla en cualquier momento antes"
    ),
    "Confirm your email address": "Confirma tu dirección de correo",
    "Dismiss": "Descartar",
    "Optional, with no obligation to confirm": "Opcional, sin obligación de confirmar",
    "This account is scheduled for permanent deletion.": "Esta cuenta está programada para su eliminación definitiva.",
    "This account will be permanently deleted in {days} days.": (
        "Esta cuenta se eliminará definitivamente en {days} días."
    ),
    "Press back again to exit": "Pulsa atrás otra vez para salir",
    # statuses & feed verbs
    "Planned": "Pendiente",
    "In progress": "En curso",
    "Paused": "En pausa",
    "Finished": "Terminado",
    "Recent activity": "Actividad reciente",
    "Dropped": "Abandonado",
    "All": "Todo",
    "wants to watch": "quiere ver",
    "is watching": "está viendo",
    "paused": "pausó",
    "finished": "terminó",
    "dropped": "abandonó",
    # show production status
    "Airing": "En emisión",
    "Ended": "Finalizada",
    "Canceled": "Cancelada",
    "In production": "En producción",
    # season/episode air status
    "Unaired": "Sin emitir",
    "Aired": "Emitida",
    "Airs on {date}": "Se emite el {date}",
    # shared
    "Cancel": "Cancelar",
    "Save": "Guardar",
    "Remove rating": "Quitar valoración",
    "Close": "Cerrar",
    "Cannot reach server": "No se puede conectar con el servidor",
    "Films": "Películas",
    "TV Shows": "Series",
    "Status": "Estado",
    "Notifications": "Notificaciones",
    # library
    "Search your library…": "Busca en tu biblioteca…",
    "Search films & shows…": "Buscar películas y series…",
    "Books": "Libros",
    "Search films, shows & books…": "Buscar películas, series y libros…",
    "Rating": "Valoración",
    "Notes": "Notas",
    "Enter a rating from 1 to 100": "Escribe una valoración de 1 a 100",
    "Allow the camera to read the ISBN barcode on a book": (
        "Permite que la cámara lea el código de barras ISBN de un libro"
    ),
    "Look up": "Buscar",
    "Scan barcode": "Escanear código de barras",
    "Scan a book's barcode": "Escanea el código de barras de un libro",
    "Point the camera at the barcode on the back of the book": (
        "Apunta la cámara al código de barras de la contraportada del libro"
    ),
    "Couldn't scan the barcode": "No se pudo leer el código de barras",
    "Search by title": "Buscar por título",
    "That's not a book barcode": "Ese no es un código de barras de libro",
    "Type the ISBN": "Escribe el ISBN",
    "Light on or off": "Encender o apagar la luz",
    "Use this edition": "Usar esta edición",
    "Choose your edition": "Elige tu edición",
    "Edition: {details}": "Edición: {details}",
    "No editions listed": "No hay ediciones listadas",
    "Other languages": "Otros idiomas",
    "Show more": "Mostrar más",
    "{n} pages (your count)": "{n} páginas (mi recuento)",
    "1 page (your count)": "1 página (mi recuento)",
    "Guessed": "Estimada",
    "Scanned": "Escaneada",
    "On screen": "En pantalla",
    "Based on the book": "Basada en el libro",
    "Based on part of this book": "Basada en parte de este libro",
    "Based on the full work": "Basada en la obra completa",
    "Also a film": "También una película",
    "Also a series": "También una serie",
    "Also on screen": "También en pantalla",
    "In your library": "En tu biblioteca",
    "Books read": "Libros leídos",
    "Reading now": "Leyendo ahora",
    "Pages read": "Páginas leídas",
    "Book": "Libro",
    "Want to read": "Quiero leer",
    "Reading": "Leyendo",
    "Read": "Leído",
    "wants to read": "quiere leer",
    "is reading": "está leyendo",
    "finished reading": "terminó de leer",
    "Page": "Página",
    "pages": "páginas",
    "{n} pages": "{n} páginas",
    "{n} page": "{n} página",
    "My edition": "Mi edición",
    "Enter a page number": "Escribe un número de página",
    "Page {n} of {total}": "Página {n} de {total}",
    "Page {n}": "Página {n}",
    "p. {n}/{total}": "p. {n}/{total}",
    "+10": "+10",
    "+25": "+25",
    "Page {n} of {total} · {percent}%": "Página {n} de {total} · {percent}%",
    "Your library is empty": "Tu biblioteca está vacía",
    "Explore to find movies and shows to track.": "Explora para encontrar películas y series que seguir.",
    "No matches for this filter": "Sin resultados para este filtro",
    "Try a different tab, or clear the filters to see your whole library.": (
        "Prueba otra pestaña, o borra los filtros para ver toda tu biblioteca."
    ),
    "Clear filters": "Borrar filtros",
    "Clear search": "Borrar búsqueda",
    'Search Explore for "{query}"': 'Buscar "{query}" en Explorar',
    "Favorite": "Favorito",
    "Unfavorite": "Quitar de favoritos",
    "Edit": "Editar",
    "Open link": "Abrir enlace",
    "Already in your library": "Ya está en tu biblioteca",
    "Delete": "Eliminar",
    "Watched next episode": "Visto el siguiente episodio",
    "Episodes watched": "Episodios vistos",
    "Show favorites only": "Mostrar solo favoritos",
    # explore
    'Added "{title}" to your library': 'Se añadió "{title}" a tu biblioteca',
    "Add to library": "Añadir a la biblioteca",
    "Trending": "Tendencias",
    "Popular": "Popular",
    # upcoming
    "TODAY": "HOY",
    "1 DAY": "1 DÍA",
    "{n} DAYS": "{n} DÍAS",
    "{n} WK": "{n} SEM.",
    "{n} WKS": "{n} SEM.",
    "{n} MO": "{n} MES",
    "{n} MOS": "{n} MESES",
    "Film release": "Estreno de la película",
    "Nothing upcoming.\nShows you track will appear here when new episodes are scheduled.": (
        "No hay nada próximo.\nLas series que sigues aparecerán aquí cuando se programen nuevos episodios."
    ),
    "Load older": "Cargar más antiguos",
    "Loading…": "Cargando…",
    # stats
    "Could not load stats": "No se pudieron cargar las estadísticas",
    "TOTAL WATCH TIME": "TIEMPO TOTAL DE VISIONADO",
    "y": "a",
    "mo": "m",
    "d": "d",
    "h": "h",
    "m": "min",
    "Overview": "Resumen",
    "Films watched": "Películas vistas",
    "Shows completed": "Series terminadas",
    "Watching now": "Viendo ahora",
    "Avg rating": "Valoración media",
    "Activity": "Actividad",
    "Eps · 7 days": "Ep. · 7 días",
    "Eps · 30 days": "Ep. · 30 días",
    "Current streak": "Racha actual",
    "Longest streak": "Mejor racha",
    "Most active day: {day}": "Día más activo: {day}",
    "Most watched shows": "Series más vistas",
    # title & episode pages
    "Details": "Detalles",
    "Episodes {avg}/100 ({n} rated)": "Episodios {avg}/100 ({n} valorados)",
    "Combined: {score}": "Combinada: {score}",
    'Marked "{title}" as rewatched': 'Se registró una repetición de "{title}"',
    "Tap to log a rewatch · long-press to see/remove past rewatches": (
        "Toca para registrar una repetición · mantén pulsado para ver/eliminar repeticiones pasadas"
    ),
    "Mark this as finished before rewatching it": "Marca esto como terminado antes de repetirlo",
    "Watch this episode before rewatching it": "Mira este episodio antes de repetirlo",
    "No rewatches yet": "Aún sin repeticiones",
    "Could not load rewatches": "No se pudieron cargar las repeticiones",
    "Remove this rewatch": "Eliminar esta repetición",
    "Could not remove that rewatch. Please try again.": "No se pudo eliminar esa repetición. Inténtalo de nuevo.",
    "Rewatch": "Repetir",
    "{n}×": "{n}×",
    "Episodes": "Episodios",
    "This show isn't linked to the catalog, so episodes and poster are unavailable.": (
        "Esta serie no está vinculada al catálogo, así que los episodios y el póster no están disponibles."
    ),
    "Link to catalog": "Vincular al catálogo",
    "Search": "Buscar",
    "No matches found": "No se encontraron resultados",
    'Linked to "{title}"': 'Vinculado a "{title}"',
    "Season": "Temporada",
    "{name} · {n} eps": "{name} · {n} ep.",
    "{name} · {n} ep": "{name} · {n} ep.",
    "{n} episodes": "{n} episodios",
    "1 episode": "1 episodio",
    "1 season": "1 temporada",
    "Could not load episodes": "No se pudieron cargar los episodios",
    "Mark watched": "Marcar como visto",
    "Tap to unmark · long-press to log a rewatch": "Toca para desmarcar · mantén pulsado para registrar una repetición",
    "Tap to undo last rewatch · long-press to log another": (
        "Toca para deshacer la última repetición · mantén pulsado para registrar otra"
    ),
    "Rate": "Valorar",
    "Rating removed": "Valoración eliminada",
    "Your rating": "Tu valoración",
    "Your rating: {rating}/100": "Tu valoración: {rating}/100",
    "Rate {name}": "Valorar {name}",
    "Mark season watched": "Marcar la temporada como vista",
    "Unmark season as watched": "Desmarcar la temporada como vista",
    "Mark whole show watched": "Marcar toda la serie como vista",
    "Unmark whole show as watched": "Desmarcar toda la serie como vista",
    "Mark earlier episodes too?": "¿Marcar también los episodios anteriores?",
    "You skipped {count} unwatched episode(s) before this one. Mark them as watched as well?": (
        "Te saltaste {count} episodio(s) sin ver antes de este. ¿Quieres marcarlos también como vistos?"
    ),
    "No, just this one": "No, solo este",
    "Mark them too": "Marcarlos también",
    "Could not mark all earlier episodes. Please try again": (
        "No se pudieron marcar todos los episodios anteriores. Inténtalo de nuevo"
    ),
    "Unmark later episodes too?": "¿Desmarcar también los episodios posteriores?",
    "{count} later episode(s) are still marked watched. Unmark them as well?": (
        "{count} episodio(s) posteriores siguen marcados como vistos. ¿Quieres desmarcarlos también?"
    ),
    "Unmark them too": "Desmarcarlos también",
    "Could not unmark all later episodes. Please try again": (
        "No se pudieron desmarcar todos los episodios posteriores. Inténtalo de nuevo"
    ),
    "Could not mark season(s) {seasons}. Please try again": (
        "No se pudieron marcar las temporadas {seasons}. Inténtalo de nuevo"
    ),
    "Cast & crew": "Reparto y equipo",
    "Director": "Director",
    "Creator": "Creador",
    "Comments": "Comentarios",
    "{eps}/{total} episodes · {pct}%": "{eps}/{total} episodios · {pct}%",
    "Could not load this title": "No se pudo cargar este título",
    "{seasons} seasons": "{seasons} temporadas",
    "{start}–present": "{start}–presente",
    "{count} ratings": "{count} valoraciones",
    "1 rating": "1 valoración",
    "Renar · 1 rating": "Renar · 1 valoración",
    "1 ep": "1 ep.",
    "1 ep · 7d · {streak}d streak": "1 ep. · 7d · racha de {streak}d",
    "New episode: {show}": "Nuevo episodio: {show}",
    "{code} · {name} · aired {date}": "{code} · {name} · emitido el {date}",
    "Renar · {count} ratings": "Renar · {count} valoraciones",
    "TMDB · {count} votes": "TMDB · {count} votos",
    "Episode": "Episodio",
    "Season {n}": "Temporada {n}",
    "Episode {n}": "Episodio {n}",
    "Compact": "Compacto",
    "Abbreviated": "Abreviado",
    "Always S01E05": "Siempre S01E05",
    "Rings": "Anillos",
    "Capsule bar": "Barra cápsula",
    "Percent chips": "Fichas de porcentaje",
    "Full text": "Texto completo",
    "Episode not found": "Episodio no encontrado",
    "Guest cast": "Reparto invitado",
    "Could not load this episode": "No se pudo cargar este episodio",
    # notifications
    "Mark all read": "Marcar todo como leído",
    "Mark as read": "Marcar como leído",
    "Read again": "Leer de nuevo",
    "Delete all": "Eliminar todo",
    "No notifications yet.\nNew episodes of shows you track will show up here.": (
        "Aún no hay notificaciones.\nLos nuevos episodios de las series que sigues aparecerán aquí."
    ),
    # social
    "Find people": "Buscar gente",
    "Feed": "Novedades",
    "Find": "Buscar",
    "Following": "Siguiendo",
    "Social": "Social",
    "Your feed is empty. Follow people in Find!": "Tu feed está vacío. ¡Sigue a gente en Buscar!",
    "Follow": "Seguir",
    "Unfollow": "Dejar de seguir",
    "No users found": "No se encontraron usuarios",
    "You are not following anyone yet": "Aún no sigues a nadie",
    "{eps}/{total} eps": "{eps}/{total} ep.",
    "{eps}/1 ep": "{eps}/1 ep.",
    "1 saved": "1 guardado",
    "{n} saved": "{n} guardados",
    "1 follower": "1 seguidor",
    "{n} followers": "{n} seguidores",
    "1 following": "1 siguiendo",
    "{n} following": "{n} siguiendo",
    "{eps} eps": "{eps} ep.",
    "TV Show · Episode grades": "Serie · Notas de los episodios",
    "TV Show · Season": "Serie · Temporada",
    # user profile
    "{time} watched": "{time} visto",
    "Nothing saved yet": "Aún no hay nada guardado",
    # comments
    "Write a comment…": "Escribe un comentario…",
    # episode grade grid
    "Share episode grades": "Compartir las notas de los episodios",
    "My grades": "Mis notas",
    "Renar average": "Media de Renar",
    "TMDB average": "Media de TMDB",
    "Could not load episode grades": "No se pudieron cargar las notas de los episodios",
    "No episodes to show yet": "Aún no hay episodios que mostrar",
    # share card rating
    "My rating on share cards": "Mi valoración en las imágenes compartidas",
    "Share images show your own rating instead of the community average.": (
        "Las imágenes que compartes muestran tu valoración en vez de la media de la comunidad."
    ),
    # library page size
    "Library page size": "Tamaño de página de la biblioteca",
    "Items loaded at a time while you scroll your library.": (
        "Elementos que se cargan cada vez al recorrer tu biblioteca."
    ),
    "Choose how many items load at a time with Premium": "Elige cuántos elementos se cargan cada vez con Premium",
    "Could not save this setting": "No se pudo guardar este ajuste",
    "Still saving the last change.": "Todavía se está guardando el último cambio.",
    # season rating
    "Rate season": "Valorar la temporada",
    "Season rating: {n}": "Valoración de la temporada: {n}",
    "Season finished. You can rate it now": "Temporada terminada. Ya puedes valorarla",
    # diary
    "Diary": "Diario",
    "Everything you watched, day by day": "Todo lo que has visto, día a día",
    "From": "Desde",
    "To": "Hasta",
    "Clear dates": "Borrar fechas",
    "Nothing watched yet": "Aún no has visto nada",
    "Nothing watched matches these filters": "Nada de lo que has visto coincide con estos filtros",
    # comments (cont.)
    "Newest first": "Más recientes primero",
    "Oldest first": "Más antiguos primero",
    # month abbreviations (media_labels.format_date)
    "Jan": "ene",
    "{day} {month} {year}": "{day} {month} {year}",
    "Feb": "feb",
    "Mar": "mar",
    "Apr": "abr",
    "May": "may",
    "Jun": "jun",
    "Jul": "jul",
    "Aug": "ago",
    "Sep": "sep",
    "Oct": "oct",
    "Nov": "nov",
    "Dec": "dic",
    "Could not load comments": "No se pudieron cargar los comentarios",
    "Load more comments": "Cargar más comentarios",
    "No comments yet. Be the first!": "Aún no hay comentarios. ¡Escribe el primero!",
    "Reply": "Responder",
    "Deleted comment": "Comentario eliminado",
    "Write a reply…": "Escribe una respuesta…",
    "1 reply": "1 respuesta",
    "{n} replies": "{n} respuestas",
    "Hide replies": "Ocultar respuestas",
    "Report": "Denunciar",
    "Unreport": "Retirar denuncia",
    "Comment reported": "Comentario denunciado",
    "Report removed": "Denuncia retirada",
    # blocking, and reporting reviews and profiles
    "Review reported": "Reseña denunciada",
    "Profile reported": "Perfil denunciado",
    "Block": "Bloquear",
    "Block author": "Bloquear autor",
    "Block {username}?": "¿Bloquear a {username}?",
    "You won't see each other's comments, reviews or profile, and you'll stop following each other.": (
        "No veréis los comentarios, las reseñas ni el perfil del otro, y dejaréis de seguiros."
    ),
    "{username} blocked": "{username} bloqueado",
    "{username} unblocked": "{username} desbloqueado",
    "Blocked users": "Usuarios bloqueados",
    "Unblock": "Desbloquear",
    "Badges": "Insignias",
    "Badge": "Insignia",
    "No badges yet": "Aún no hay insignias",
    "You earned a badge": "Has conseguido una insignia",
    "View badge": "Ver la insignia",
    "Show all {n}": "Mostrar las {n}",
    "Earned {date}": "Conseguida el {date}",
    "Silver": "Plata",
    "Gold": "Oro",
    "On air": "En antena",
    "Binge": "Maratón",
    "Premiere night": "Noche de estreno",
    "Finale": "Gran final",
    "Daily streak": "Racha diaria",
    "Daily streak: {days} · longest {longest}": "Racha diaria: {days} · la más larga {longest}",
    "{n} day": "{n} día",
    "{n} days": "{n} días",
    "{n} day in a row": "{n} día seguido",
    "{n} days in a row": "{n} días seguidos",
    "An episode within a day of airing": "Un episodio el día de su emisión o el siguiente",
    "{n} episodes within a day of airing": "{n} episodios el día de su emisión o el siguiente",
    "An episode in 24 hours": "Un episodio en 24 horas",
    "{n} episodes in 24 hours": "{n} episodios en 24 horas",
    "A season premiere within a day of airing": "Un estreno de temporada el día de su emisión o el siguiente",
    "Season premieres of {n} shows within a day of airing": (
        "Estrenos de temporada de {n} series el día de su emisión o el siguiente"
    ),
    "A series finale within a day of airing": "El final de una serie el día de su emisión o el siguiente",
    "{n} series finales within a day of airing": "Los finales de {n} series el día de su emisión o el siguiente",
    "You haven't blocked anyone": "No has bloqueado a nadie",
    "Like": "Me gusta",
    "Unlike": "Quitar me gusta",
    # profile
    "Saved": "Guardados",
    "Watched": "Visto",
    "Followers": "Seguidores",
    "Could not load profile": "No se pudo cargar el perfil",
    "Account": "Cuenta",
    "Edit profile": "Editar perfil",
    "Name, email and photo": "Nombre, correo y foto",
    "Change password": "Cambiar la contraseña",
    "Activity feed": "Actividad",
    "Appearance": "Apariencia",
    "Theme": "Tema",
    "Language": "Idioma",
    "Session": "Sesión",
    "Sign out": "Cerrar sesión",
    "About": "Acerca de",
    "Server version": "Versión del servidor",
    # in-app update (Profile → App version)
    "{current} · {latest} available": "{current} · {latest} disponible",
    "Update": "Actualizar",
    "Downloading… {percent}%": "Descargando… {percent}%",
    "Renar {version} is available": "Renar {version} está disponible",
    # desktop in-app updater (Settings › Updates, the banner)
    "Renar {version} is installed. It starts when you close Renar.": (
        "Renar {version} está instalado. Se inicia al cerrar Renar."
    ),
    "Ready to install": "Listo para instalar",
    "Not checked yet": "Aún no se ha comprobado",
    "This copy was built from source. Update it with git pull and a new build.": (
        "Esta copia se compiló desde el código fuente. Actualízala con git pull y una nueva compilación."
    ),
    "Up to date. Checked at {time}.": "Está al día. Comprobado a las {time}.",
    "Renar {version} has no build for this system yet.": (
        "Renar {version} todavía no tiene versión para este sistema."
    ),
    "Renar {version} isn't signed with Renar's release key, so it isn't offered.": (
        "Renar {version} no está firmado con la clave de publicación de Renar, así que no se ofrece."
    ),
    "Renar {version} is skipped.": "Renar {version} se omite.",
    "The download stopped getting data, so it wasn't installed. Try again.": (
        "La descarga dejó de recibir datos, así que no se instaló. Inténtalo de nuevo."
    ),
    "The download took longer than 30 minutes and was stopped. Try again.": (
        "La descarga tardó más de 30 minutos y se detuvo. Inténtalo de nuevo."
    ),
    "This build can't check downloads, so the update wasn't installed.": (
        "Esta versión no puede comprobar las descargas, así que la actualización no se instaló."
    ),
    "No permission to update Renar, so it wasn't changed.": (
        "Sin permiso para actualizar Renar, así que no se cambió."
    ),
    "The update is already being installed.": "La actualización ya se está instalando.",
    "No downloaded update is ready to install. Tap Update first.": (
        "No hay ninguna actualización descargada lista para instalar. Pulsa primero en Actualizar."
    ),
    "Couldn't install the update, so Renar is unchanged. Get the new version from {url}.": (
        "No se pudo instalar la actualización, así que Renar sigue igual. Descarga la nueva versión desde {url}."
    ),
    "Update and restart": "Actualizar y reiniciar",
    "Check for updates automatically": "Buscar actualizaciones automáticamente",
    "Check now": "Buscar ahora",
    "Skip this version": "Omitir esta versión",
    "Stop skipping": "Dejar de omitir",
    "Updates": "Actualizaciones",
    "The download didn't match its checksum or size, so it wasn't installed. Try again.": (
        "La descarga no coincide con la suma de comprobación ni con el tamaño, "
        "así que no se instaló. Inténtalo de nuevo."
    ),
    "The download isn't signed with Renar's release key, so it wasn't installed.": (
        "La descarga no está firmada con la clave de publicación de Renar, así que no se instaló."
    ),
    "Couldn't download the update. Check your connection and try again.": (
        "No se pudo descargar la actualización. Comprueba la conexión e inténtalo de nuevo."
    ),
    "The download took longer than 30 minutes and was stopped. Tap Update to continue where it stopped.": (
        "La descarga tardó más de 30 minutos y se detuvo. Toca Actualizar para continuar donde se quedó."
    ),
    "The update is larger than 200 MB, so it wasn't downloaded.": (
        "La actualización pesa más de 200 MB, así que no se descargó."
    ),
    "A newer version is larger than 200 MB, so Renar can't download it here.": (
        "Una versión nueva pesa más de 200 MB, así que Renar no puede descargarla aquí."
    ),
    "The update's download address isn't https, so it wasn't downloaded.": (
        "La dirección de descarga de la actualización no es https, así que no se descargó."
    ),
    "A newer version's download address isn't https, so Renar won't download it.": (
        "La dirección de descarga de una versión nueva no es https, así que Renar no la descargará."
    ),
    "Couldn't check for updates. Try again later.": ("No se pudieron buscar actualizaciones. Inténtalo más tarde."),
    "A plain-http server address saved by an older version was removed: this app uses https servers only.": (
        "Se quitó una dirección de servidor en http sin cifrar "
        "guardada por una versión anterior: la app solo usa servidores https."
    ),
    "Allow Renar to install updates, then tap Update again.": (
        "Permite que Renar instale actualizaciones y luego toca Actualizar de nuevo."
    ),
    "Couldn't start the installer.": "No se pudo abrir el instalador.",
    "Checked and ready. If Play Protect blocks it, tap More details, then Install anyway.": (
        "Comprobada y lista. Si Play Protect la bloquea, toca Más detalles y luego Instalar de todos modos."
    ),
    "Unavailable": "No disponible",
    "Current password": "Contraseña actual",
    "New password (min 8 chars)": "Nueva contraseña (mín. 8 caracteres)",
    "Password changed": "Contraseña cambiada",
    "Gruvbox soft": "Gruvbox suave",
    "Default": "Predeterminado",
    "Default theme": "Tema predeterminado",
    "Light theme": "Tema claro",
    "Dark theme": "Tema oscuro",
    "Midnight violet": "Violeta medianoche",
    "Light": "Claro",
    "Gruvbox hard": "Gruvbox duro",
    "Gruvbox light": "Gruvbox claro",
    "Nord": "Nord",
    "Dracula": "Dracula",
    "Solarized light": "Solarized claro",
    "Solarized dark": "Solarized oscuro",
    "Catppuccin mocha": "Catppuccin mocha",
    "Monokai": "Monokai",
    "One Dark": "One Dark",
    "Everforest": "Everforest",
    "Everforest light": "Everforest claro",
    "Catppuccin latte": "Catppuccin latte",
    "Ayu dark": "Ayu oscuro",
    "Ayu light": "Ayu claro",
    # edit profile
    "Applying…": "Aplicando…",
    "An image is still being applied.": "Todavía se está aplicando una imagen.",
    "Photo updated ✓": "Foto actualizada ✓",
    "Upload failed": "Falló la subida",
    "No file selected": "No se seleccionó ningún archivo",
    "Could not read that file": "No se pudo leer ese archivo",
    "Uploading…": "Subiendo…",
    'Type "{username}" to confirm': 'Escribe "{username}" para confirmar',
    "Username does not match": "El nombre de usuario no coincide",
    "Delete account?": "¿Eliminar la cuenta?",
    (
        "Your account, library, episode history, comments and follows will be deleted "
        "after a waiting period. Until it ends, you can cancel from your profile."
    ): (
        "Tu cuenta, biblioteca, historial de episodios, comentarios y seguimientos se eliminarán tras "
        "un período de espera. Hasta que termine, puedes cancelarlo desde tu perfil."
    ),
    "Delete forever": "Eliminar para siempre",
    "Profile saved": "Perfil guardado",
    "Your email changes to {email} once you enter the codes we sent.": (
        "Tu correo cambia a {email} cuando introduzcas los códigos que te enviamos."
    ),
    "Enter the code": "Introduce el código",
    "This account has an authenticator: enter its code too.": (
        "Esta cuenta tiene un autenticador: introduce también su código."
    ),
    "Cancel the change": "Cancelar el cambio",
    "Email change cancelled": "Cambio de correo cancelado",
    "Your email change to {email} isn't confirmed yet. Until then you keep using your current one.": (
        "El cambio de tu correo a {email} aún no está confirmado. Mientras tanto sigues usando el actual."
    ),
    "Profile settings": "Ajustes de perfil",
    "Save changes": "Guardar cambios",
    "Delete account…": "Eliminar cuenta…",
    # import
    "Import": "Importar",
    "Overall progress": "Progreso total",
    "Import failed: {error}": "Falló la importación: {error}",
    "Import complete": "Importación completada",
    "{n} updated with new data": "{n} actualizados con nuevos datos",
    "1 updated with new data": "1 actualizado con nuevos datos",
    "{n} already in your library": "{n} ya en tu biblioteca",
    "Go to library": "Ir a la biblioteca",
    "Matching shows": "Emparejando series",
    "Importing episode history": "Importando el historial de episodios",
    "Matching movies": "Emparejando películas",
    "Importing comments": "Importando comentarios",
    "Importing rewatches": "Importando repeticiones",
    "Couldn't match ({n})": "No se pudieron emparejar ({n})",
    "These may not be in the catalog yet, or the title didn't match closely enough. Try re-running the import later.": (
        "Puede que aún no estén en el catálogo, o que el título no coincidiera lo suficiente. "
        "Prueba a repetir la importación más tarde."
    ),
    # export
    "Export your data": "Exportar tus datos",
    "Download everything Renar stores about your account": "Descarga todo lo que Renar guarda de tu cuenta",
    "Request export": "Solicitar exportación",
    "Download": "Descargar",
    "Queued…": "En espera…",
    "Preparing your export…": "Preparando tu exportación…",
    "Your export is ready.": "Tu exportación está lista.",
    "Export failed: {error}": "Falló la exportación: {error}",
    "Requesting…": "Solicitando…",
    "Could not save the file": "No se pudo guardar el archivo",
    "Request a new export": "Solicitar nueva exportación",
    "Retry export": "Reintentar la exportación",
    "A full copy of everything Renar knows about your account, ready to download.": (
        "Una copia completa de todo lo que Renar sabe sobre tu cuenta, lista para descargar."
    ),
    (
        "Available to every account. A fresh export can be requested every 7 days "
        "(1 day for premium). Premium never changes whether you can export, only how "
        "often and how quickly."
    ): (
        "Disponible para todas las cuentas. Se puede pedir una exportación nueva cada 7 días "
        "(1 día para premium). Premium nunca cambia si puedes exportar, solo la frecuencia y la rapidez."
    ),
    # import (unified: backend auto-detects the origin)
    "Restore a Renar export, or migrate from TV Time": "Restaura una exportación de Renar o migra desde TV Time",
    "Choose export file": "Elegir archivo de exportación",
    "Restoring profile settings": "Restaurando los ajustes de perfil",
    "Importing library": "Importando la biblioteca",
    "Restoring follows": "Restaurando los seguidos",
    "Library entries added": "Elementos añadidos a la biblioteca",
    "Episodes recorded": "Episodios registrados",
    "Comments imported": "Comentarios importados",
    "Shows matched": "Series encontradas",
    "Movies matched": "Películas encontradas",
    "Rewatches recorded": "Repeticiones registradas",
    "Follows restored": "Seguidos restaurados",
    "Blocks restored": "Bloqueos restaurados",
    "{n} entries already in your library": "{n} ya estaban en tu biblioteca",
    "1 entry already in your library": "1 entrada ya estaba en tu biblioteca",
    "{n} follows already in place": "{n} seguidos ya estaban activos",
    "1 follow already in place": "1 seguido ya estaba activo",
    "{n} comments couldn't be reattached": "{n} comentarios no se pudieron reenlazar",
    "1 comment couldn't be reattached": "1 comentario no se pudo reenlazar",
    "Importing lists": "Importando las listas",
    "Importing reviews": "Importando las reseñas",
    "Restoring pictures": "Restaurando las imágenes",
    "Lists restored": "Listas restauradas",
    "Reviews restored": "Reseñas restauradas",
    "Pictures restored": "Imágenes restauradas",
    "{n} reviews couldn't be restored": "{n} reseñas no se pudieron restaurar",
    "1 review couldn't be restored": "1 reseña no se pudo restaurar",
    "{n} pictures couldn't be restored": "{n} imágenes no se pudieron restaurar",
    "1 picture couldn't be restored": "1 imagen no se pudo restaurar",
    "Source": "Origen",
    "Choose a source above first": "Elige primero un origen arriba",
    "{n} failed due to a server error, try re-running the import": (
        "{n} fallaron por un error del servidor, intenta volver a ejecutar la importación"
    ),
    (
        "Pick where your export is from below, then upload the file. Renar checks "
        "it matches before importing anything, so a wrong guess never overwrites "
        "your library."
    ): (
        "Indica el origen de tu exportación abajo y sube el archivo. Renar lo verifica antes de importar nada, así "
        "que una elección incorrecta nunca sobrescribe tu biblioteca."
    ),
    # premium
    "Premium": "Premium",
    "Verified": "Verificado",
    "Reviewer": "Reseñador",
    "First crew": "Primera tripulación",
    "First crew: helped test Renar before its release": (
        "Primera tripulación: ayudó a probar Renar antes del lanzamiento"
    ),
    "Yours for life": "Tuyo para siempre",
    "Active until {date}": "Activo hasta {date}",
    "Not active": "No activo",
    "Ask the server admin to activate premium on your account.": (
        "Pide a la administración del servidor que active premium en tu cuenta."
    ),
    "Badge, colors and custom posters": "Insignia, colores y pósteres personalizados",
    "Preview": "Vista previa",
    "Style": "Estilo",
    "Ring around your photo": "Anillo alrededor de tu foto",
    "Username color": "Color del nombre de usuario",
    "Verification": "Verificación",
    "Your account is verified": "Tu cuenta está verificada",
    "Verification request pending": "Solicitud de verificación pendiente",
    "Withdraw request": "Retirar solicitud",
    "Request verification": "Solicitar verificación",
    "Verification is a Premium add-on for public figures: opt in and your badge upgrades from Premium to Verified.": (
        "La verificación es un complemento premium para figuras públicas: actívala y tu insignia "
        "pasa de premium a verificada."
    ),
    "Custom posters": "Pósteres personalizados",
    "Changing posters is a premium feature.": "Cambiar los pósteres es una función premium.",
    "About premium": "Sobre premium",
    "Change poster": "Cambiar póster",
    "Poster updated": "Póster actualizado",
    "Official posters": "Pósteres oficiales",
    "No alternate posters found": "No se encontraron pósteres alternativos",
    "Could not load posters": "No se pudieron cargar los pósteres",
    "Upload image": "Subir imagen",
    "Use default poster": "Usar el póster predeterminado",
    "Custom backdrops": "Fondos personalizados",
    "Changing backdrops is a premium feature.": "Cambiar los fondos es una función premium.",
    "Change backdrop": "Cambiar fondo",
    "Backdrop updated": "Fondo actualizado",
    "Official backdrops": "Fondos oficiales",
    "No alternate backdrops found": "No se encontraron fondos alternativos",
    "Could not load backdrops": "No se pudieron cargar los fondos",
    "Use default backdrop": "Usar el fondo predeterminado",
    "Custom episode stills": "Imágenes de episodio personalizadas",
    "Changing episode stills is a premium feature.": "Cambiar las imágenes de episodio es una función premium.",
    "Change episode still": "Cambiar imagen del episodio",
    "Episode still updated": "Imagen del episodio actualizada",
    "Official stills": "Imágenes oficiales",
    "No alternate stills found": "No se encontraron imágenes alternativas",
    "Could not load stills": "No se pudieron cargar las imágenes",
    "Use default still": "Usar la imagen predeterminada",
    "Background image": "Imagen de fondo",
    "Upload an image to show behind your profile header.": (
        "Sube una imagen para mostrar detrás del encabezado de tu perfil."
    ),
    "Upload background image": "Subir imagen de fondo",
    "Remove background": "Eliminar fondo",
    # upcoming countdowns (past)
    "1 DAY AGO": "HACE 1 DÍA",
    "{n} DAYS AGO": "HACE {n} DÍAS",
    "{n} WK AGO": "HACE {n} SEM.",
    "{n} WKS AGO": "HACE {n} SEM.",
    "{n} MO AGO": "HACE {n} MES",
    "{n} MOS AGO": "HACE {n} MESES",
    "{n} YR AGO": "HACE {n} AÑO",
    "{n} YRS AGO": "HACE {n} AÑOS",
    "Today": "Hoy",
    "Coming up": "Más adelante",
    "Back to today": "Volver a hoy",
    # ranking, ratings, genres, premium, avatar/background pickers
    "#{rank}": "#{rank}",
    "Avg {avg} · {count} rated": "Media {avg} · {count} valoradas",
    "By day of week": "Por día de la semana",
    "Could not load ranking": "No se pudo cargar la clasificación",
    "Custom photo ring & username color": "Anillo de foto y color de nombre personalizados",
    "Custom posters, backdrops & episode stills": "Pósteres, fondos e imágenes de episodio personalizados",
    "Custom profile background image": "Imagen de fondo de perfil personalizada",
    "Custom watch-status colors": "Colores personalizados del estado de visionado",
    "Dislike": "No me gusta",
    "Drag to choose what part is visible": "Arrastra para elegir la parte visible",
    "Extra app themes": "Temas adicionales de la app",
    "Genres": "Géneros",
    "Leaderboard rankings": "Tablas de clasificación",
    "More episode label formats": "Más formatos de etiqueta de episodio",
    "No genres yet": "Aún sin géneros",
    "No ratings yet": "Aún sin valoraciones",
    "No shows watched yet": "Aún no has visto ninguna serie",
    "Position your photo": "Coloca tu foto",
    "Premium badge next to your name": "Insignia premium junto a tu nombre",
    "Premium unlocks your rank by total watch time": "Premium desbloquea tu clasificación por tiempo total visto",
    "Priority access to free features": "Acceso prioritario a las funciones gratuitas",
    "Ranking": "Clasificación",
    "Rankings are a premium feature": "Las clasificaciones son una función premium",
    "Rating distribution": "Distribución de valoraciones",
    "Ratings": "Valoraciones",
    "Remove dislike": "Quitar no me gusta",
    "Requires Premium": "Requiere Premium",
    "Tap to see what premium unlocks": "Toca para ver qué desbloquea premium",
    "Total rated": "Total valoradas",
    "Unlock more themes with Premium": "Desbloquea más temas con Premium",
    "Verified badge for public figures": "Insignia verificada para figuras públicas",
    "What premium includes": "Qué incluye premium",
    "Your profile photo sits in the circle. Drag to choose what shows behind it": (
        "Tu foto de perfil está en el círculo. Arrastra para elegir qué se ve detrás"
    ),
    "of {total}": "de {total}",
    "of {total} · {standing}": "de {total} · {standing}",
    "#{rank} of {total}": "#{rank} de {total}",
    "#{rank} of {total} · {standing}": "#{rank} de {total} · {standing}",
    "top {pct}%": "el {pct}% superior",
    "bottom {pct}%": "el {pct}% inferior",
    "Premium unlocks your ranking": "Premium desbloquea tu clasificación",
    "{week} eps · 7d · {streak}d streak": "{week} ep. · 7d · racha de {streak}d",
    # home
    "Home": "Inicio",
    "Continue-watching hero": "Tarjeta de continuar viendo",
    "Show a large featured card for your most recent watch at the top of Home.": (
        "Muestra una tarjeta grande con lo último que viste en la parte superior de Inicio."
    ),
    "Show original titles": "Mostrar títulos originales",
    "Always show each title in its original language instead of yours.": (
        "Muestra siempre cada título en su idioma original en lugar del tuyo."
    ),
    "Open on Home": "Abrir en Inicio",
    "Launch into Home instead of Library.": "Iniciar en Inicio en lugar de Biblioteca.",
    "CONTINUE": "CONTINUAR",
    "Mark next episode watched": "Marcar visto el siguiente episodio",
    "Mark as watched": "Marcar como vista",
    "ALSO IN PROGRESS": "TAMBIÉN EN CURSO",
    "Nothing in progress": "Nada en curso",
    "Pick something up on your library to see it here.": "Elige algo en tu biblioteca para verlo aquí.",
    "See full library →": "Ver biblioteca completa →",
    # home progress style
    "Home progress style": "Estilo de progreso de Inicio",
    "Colors & styles": "Colores y estilos",
    "Unlock custom colors with Premium": "Desbloquea colores personalizados con Premium",
    "Choose how season and series progress show up on Home.": (
        "Elige cómo se muestra el progreso de temporada y serie en Inicio."
    ),
    "Colors": "Colores",
    "Season progress color": "Color del progreso de temporada",
    "Series progress color": "Color del progreso de serie",
    "Custom colors are a Premium feature.": "Los colores personalizados son una función premium.",
    "Unlock with Premium": "Desbloquear con Premium",
    "More Home progress styles & colors": "Más estilos y colores de progreso en Inicio",
    "Unlock more styles with Premium": "Desbloquea más estilos con Premium",
    "Set as default": "Establecer como predeterminado",
    "Apply this hex color": "Aplicar este color hex",
    # episode label style
    "Episode label": "Etiqueta de episodio",
    "Choose how season and episode numbers show up next to episode titles.": (
        "Elige cómo se muestran los números de temporada y episodio junto al título de los episodios."
    ),
    # library updates
    "Remove": "Eliminar",
    'Remove "{title}"?': '¿Eliminar "{title}"?',
    "This will also erase its logged progress and rating. It can't be undone.": (
        "Esto también eliminará el progreso y la valoración registrados. No se puede deshacer."
    ),
    "Mark as {status}": "Marcar como {status}",
    # library status colors
    "Status colors": "Colores de estado",
    "Choose an accent color for each status. It shows up as the badge bar on Library cards.": (
        "Elige un color de acento para cada estado. Aparece como la barra de etiqueta en las tarjetas de la Biblioteca."
    ),
    "Custom status colors are a Premium feature.": "Los colores de estado personalizados son una función premium.",
    # appearance colors (pill colors tab)
    "Pill colors": "Colores de la píldora",
    "Countdown pill": "Píldora de cuenta atrás",
    "Choose a color for each countdown tier on Upcoming: today/tomorrow, this week, later, and past.": (
        "Elige un color para cada nivel de la cuenta atrás en Próximos: hoy/mañana, esta semana, más adelante y pasado."
    ),
    "Today / tomorrow": "Hoy / mañana",
    "This week": "Esta semana",
    "Later": "Más adelante",
    "Weeks out": "Semanas más adelante",
    "Past": "Pasado",
    "A few days ago": "Hace unos días",
    # comments
    "Post": "Publicar",
    # welcome / onboarding
    "Welcome to Renar": "Bienvenido/a a Renar",
    "Your films, shows & books in one place. Here's a quick look at what's where.": (
        "Tus películas, series y libros en un solo lugar. Un repaso rápido a dónde está cada cosa."
    ),
    (
        "Your continue-watching hub: pick up where you left off. The logo in the top-left corner (shown the same way "
        "on every other tab) always brings you back here."
    ): (
        "Tu punto de partida para seguir viendo: retoma donde lo dejaste. El logotipo en la esquina superior "
        "izquierda (igual en todas las pestañas) siempre te trae de vuelta aquí."
    ),
    "Everything you're watching, watched, or plan to watch. Add titles and track progress season by season.": (
        "Todo lo que estás viendo, has visto o planeas ver. "
        "Añade títulos y haz seguimiento del progreso temporada a temporada."
    ),
    "Discover new films and shows, browse by genre, and see what's trending.": (
        "Descubre nuevas películas y series, navega por géneros y mira qué está en tendencia."
    ),
    "New episodes and releases for the titles you follow, so you never miss a premiere.": (
        "Nuevos episodios y estrenos de los títulos que sigues, para que no te pierdas ningún estreno."
    ),
    "Your watch time, ratings, and genre breakdown: a look back at everything you've watched.": (
        "Tu tiempo de visionado, las valoraciones y la distribución por géneros: un repaso a todo lo que has visto."
    ),
    "Profile & friends": "Perfil y amigos",
    "Customize your profile, follow friends, and see their activity from the Profile tab.": (
        "Personaliza tu perfil, sigue a amigos y ve su actividad desde la pestaña Perfil."
    ),
    "Get Started": "Empezar",
    "Next": "Siguiente",
    "Previous": "Anterior",
    "Skip": "Omitir",
    "Tap the highlighted logo above to continue": "Toca el logotipo destacado de arriba para continuar",
    "Tap the highlighted tab below to continue": "Toca la pestaña destacada de abajo para continuar",
    # episode
    "No more episodes": "Sin más episodios",
    # about
    "About Renar": "Sobre Renar",
    "The name, the mark and the palette": "El nombre, la marca y la paleta",
    "The journey, and the vessel that holds it.": "El viaje, y la vasija que lo contiene.",
    "The name": "El nombre",
    'Where "Renar" comes from, and how it\'s said.': 'De dónde viene "Renar", y cómo se pronuncia.',
    "The mark & the palette": "La marca y la paleta",
    "Legal": "Legal",
    "Data sources, privacy policy and terms": "Fuentes de datos, política de privacidad y términos",
    "Content data": "Datos de contenido",
    "Where Renar's film, TV and book data comes from.": (
        "De dónde vienen los datos de películas, series y libros de Renar."
    ),
    "Renar uses The Movie Database (TMDB) to fetch posters, titles, and episode data.": (
        "Renar usa The Movie Database (TMDB) para obtener pósteres, títulos y datos de episodios."
    ),
    "TheTVDB is used as a fallback when TMDB has no match for a title.": (
        "TheTVDB se usa como alternativa cuando TMDB no encuentra coincidencia para un título."
    ),
    "Policies": "Políticas",
    "Where to find our legal documents.": "Dónde encontrar nuestros documentos legales.",
    "Privacy Policy": "Política de privacidad",
    "Terms of Service": "Términos del servicio",
    "I'm 14 or older and I accept the {terms} and the {privacy}": (
        "Tengo 14 años o más y acepto los {terms} y la {privacy}"
    ),
    "Tick the box to accept the Terms and confirm your age": (
        "Marca la casilla para aceptar los Términos y confirmar tu edad"
    ),
    "Etymology": "Etimología",
    "The spiral's meaning, and the colors it's drawn in.": (
        "El significado de la espiral, y los colores en que está dibujada."
    ),
    ('"Renar" is built from ren (journey, the course of a life) and -ar (vessel, the thing that holds and endures).'): (
        '"Renar" se forma a partir de ren (viaje, el curso de una vida) y -ar (vasija, aquello que contiene y perdura).'
    ),
    "ren: journey": "ren: viaje",
    (
        "From a root for flowing and running its course, the same one behind old Celtic river names such as "
        "the Rhine (Gaulish Rēnos): a life, like a current, moves on and doesn't repeat itself."
    ): (
        "De una raíz que significa fluir y seguir su curso, la misma de los antiguos nombres celtas de ríos "
        "como el Rin (en galo, Rēnos): una vida, como una corriente, avanza y no se repite."
    ),
    "-ar: vessel": "-ar: vasija",
    (
        'A Latin suffix still alive in Galician, the one in pomar (orchard, "place of apples") and fogar '
        '(hearth, "place of fire"): a small ending that turns a thing into the place where it gathers and '
        "stays."
    ): (
        'Un sufijo latino aún vivo en gallego, el de pomar ("lugar de manzanas") y fogar ("lugar del '
        'fuego"): una pequeña terminación que convierte una cosa en el lugar donde se reúne y permanece.'
    ),
    "Pronunciation": "Pronunciación",
    "REN-ar, /ˈre.nar/, with a rolled r, as in Galician.": "REN-ar, /ˈre.nar/, con una erre fuerte, como en gallego.",
    (
        "It names two things at once: the journey itself, the continuous thread of a life, with every book, film, "
        "city and encounter along it; and the vessel that keeps it, the record without which the journey would leave "
        "no trace."
    ): (
        "Nombra dos cosas a la vez: el viaje mismo, el hilo continuo de una vida, con cada libro, película, ciudad y "
        "encuentro a lo largo de él; y la vasija que lo guarda, el registro sin el cual el viaje no dejaría rastro."
    ),
    (
        "Renar isn't an attested historical word. It's built to sound like one, inspired by the phonology of ancient "
        "Gallaecian and Proto-Celtic, the same way many enduring names are: a coherent invented history, not a claim "
        "to authenticity."
    ): (
        "Renar no es una palabra históricamente atestiguada. Está construida para sonar como si lo fuera, inspirada "
        "en la fonología del galaico antiguo y del protocelta, igual que muchos nombres perdurables: una historia "
        "inventada coherente, no una pretensión de autenticidad."
    ),
    "The mark": "La marca",
    (
        "Every life shares the same few things: a point where it starts, a line, and two rings around them. "
        "Everything else is personal: where the point sits, how big the circle is, how far apart the rings "
        "are, how thick the line runs and which way it goes. This mark is one life drawn that way."
    ): (
        "Toda vida comparte las mismas pocas cosas: un punto donde empieza, una línea y dos anillos "
        "alrededor. Todo lo demás es personal: dónde está el punto, el tamaño del círculo, la distancia "
        "entre los anillos, el grosor de la línea y el camino que toma. Esta marca es una vida dibujada "
        "así."
    ),
    "The point: the start": "El punto: el comienzo",
    (
        "You, at birth. It's also the vessel: it goes with you and carries your record, whether that's an "
        "app, a diary or only memory. It can sit at the centre or nearer one edge, so some roads ahead are "
        "longer than others."
    ): (
        "Tú, al nacer. También es la vasija: va contigo y guarda tu registro, ya sea una app, un diario o "
        "solo la memoria. Puede estar en el centro o más cerca de un borde, así que algunos caminos por "
        "delante son más largos que otros."
    ),
    "The line: ren": "La línea: ren",
    (
        "Your life. It thins as it goes, like a crayon wearing down, because time is being spent; how thick "
        "it starts and how fast it thins differ for everyone. Some lines run straight from start to end; "
        "others loop and spiral, living more in the same time. The finished line is the renar: the log of a "
        "life."
    ): (
        "Tu vida. Se va adelgazando, como una cera que se gasta, porque el tiempo se va gastando; el grosor "
        "con el que empieza y lo rápido que adelgaza son distintos para cada uno. Unas líneas van rectas "
        "del comienzo al final; otras dan vueltas en espiral y viven más en el mismo tiempo. La línea "
        "terminada es el renar: el registro de una vida."
    ),
    "The rings: the end": "Los anillos: el final",
    (
        "Reaching the inner ring is when the end is marked. The gap after it is extra time, like stoppage "
        "time in a match: some lives end right at the first ring, others get a few more minutes, but every "
        "line ends before the second. Past it lies the otherworld."
    ): (
        "Llegar al anillo interior es cuando el final queda marcado. El hueco que viene después es tiempo "
        "extra, como el descuento en un partido: unas vidas terminan justo en el primer anillo, otras ganan "
        "unos minutos más, pero toda línea termina antes del segundo. Más allá está el Otro Mundo."
    ),
    (
        "The spiral and its ring take their shape from the cup-and-ring carvings "
        "left across Atlantic Galicia in the Bronze Age, and from the old "
        "tradition of giving a seal or coin die a fixed boundary to live inside."
    ): (
        "La espiral y su anillo toman su forma de los petroglifos de cazoletas "
        "y anillos que dejó la Galicia atlántica en la Edad del Bronce, y de la "
        "vieja tradición de dar a un sello o cuño de moneda un límite fijo en el "
        "que vivir."
    ),
    (
        "The rings are the threshold of the otherworld of Celtic and Galician lore, which the dead reach by "
        "a crossing, much as Charon ferried them in Greek myth. Galicia still says that whoever doesn't go "
        "to San Andrés de Teixido alive goes there dead."
    ): (
        "Los anillos son el umbral del Otro Mundo de la tradición celta y gallega, al que los muertos "
        "llegan por una travesía, como en la barca de Caronte del mito griego. En Galicia aún se dice que a "
        "San Andrés de Teixido va de muerto quien no fue de vivo."
    ),
    "The palette": "La paleta",
    (
        "Granite and weathered bronze rather than terracotta and cream: colors worn by permanence, not warmed by "
        "nostalgia."
    ): (
        "Granito y bronce envejecido en vez de terracota y crema: colores desgastados por la permanencia, no "
        "calentados por la nostalgia."
    ),
    "Slate ink": "Tinta de pizarra",
    "The mark and the type.": "La marca y el tipo de letra.",
    "Patina": "Pátina",
    "The single accent color, used once per view.": "El único color de acento, usado una vez por pantalla.",
    "Bronze": "Bronce",
    "Reserved for the point where the line starts.": "Reservado para el punto donde empieza la línea.",
    "Stone": "Piedra",
    "The ground the mark rests on.": "El fondo sobre el que descansa la marca.",
    "On dark": "Sobre oscuro",
    "On light": "Sobre claro",
    "Loading more…": "Cargando más…",
    "End of the list": "Fin de la lista",
    # custom themes
    "Custom themes": "Temas personalizados",
    "Build your own theme with Premium": "Crea tu propio tema con Premium",
    "New custom theme": "Nuevo tema personalizado",
    "New theme": "Nuevo tema",
    "No custom themes yet.": "Aún no tienes temas personalizados.",
    "Building new custom themes is a Premium feature. Existing ones still apply.": (
        "Crear nuevos temas personalizados es una función Premium. Los ya creados siguen aplicándose."
    ),
    "Apply": "Aplicar",
    'Using "{label}"': 'Usando "{label}"',
    "Switch back": "Volver al anterior",
    "Share": "Compartir",
    "Share season": "Compartir temporada",
    'Share "{label}"': 'Compartir "{label}"',
    "Anyone can import this code to get an identical theme.": (
        "Cualquiera puede importar este código para obtener un tema idéntico."
    ),
    "Copy code": "Copiar código",
    "Copied to clipboard": "Copiado al portapapeles",
    "Download .json": "Descargar .json",
    "Delete this theme?": "¿Eliminar este tema?",
    "Could not delete this theme": "No se pudo eliminar este tema",
    "Could not import this theme": "No se pudo importar este tema",
    "Could not save this theme": "No se pudo guardar este tema",
    "Could not switch back": "No se pudo volver al tema anterior",
    "Import a theme": "Importar un tema",
    "Paste a theme code": "Pega un código de tema",
    "Import code": "Importar código",
    "Pick .json file": "Elegir archivo .json",
    "or": "o",
    "Paste from clipboard": "Pegar desde el portapapeles",
    "Paste a code someone shared with you, or pick an exported .json file.": (
        "Pega un código que alguien compartió contigo, o elige un archivo .json exportado."
    ),
    "Ready to import": "Listo para importar",
    "Untitled theme": "Tema sin nombre",
    "That doesn't look like a valid theme code": "Eso no parece un código de tema válido",
    "That doesn't look like a valid theme file": "Eso no parece un archivo de tema válido",
    "Theme imported": "Tema importado",
    "Theme saved": "Tema guardado",
    "Could not apply this theme": "No se pudo aplicar este tema",
    "Saved, but could not refresh the live theme": "Guardado, pero no se pudo actualizar el tema activo",
    "Name": "Nombre",
    "Dark": "Oscuro",
    "Fix the seed color first": "Corrige primero el color base",
    "Left unset, an accent falls back to the default theme's.": (
        "Si no se define, un acento usa el del tema predeterminado."
    ),
    "Primary": "Primario",
    "Secondary": "Secundario",
    "Tertiary": "Terciario",
    "Error": "Error",
    "Theme colors (optional)": "Colores del tema (opcional)",
    "Left unset, these come from the base color automatically.": (
        "Si no se definen, se derivan automáticamente del color base."
    ),
    "Sample text on this theme.": "Texto de ejemplo en este tema.",
    "Save theme": "Guardar tema",
    "Required": "Obligatorio",
    "Building custom themes is a Premium feature.": "Crear temas personalizados es una función Premium.",
    "Or enter a custom hex color": "O introduce un color hexadecimal personalizado",
    "Edit theme": "Editar tema",
    "Base color": "Color base",
    "Sets the whole look: every other color in the app is derived from this one.": (
        "Define todo el aspecto: el resto de colores de la app se derivan de este."
    ),
    "More colors": "Más colores",
    "Quick picks": "Selección rápida",
    "Fine-tune colors (optional)": "Ajustar colores (opcional)",
    "Medals & stats": "Medallas y estadísticas",
    "Stats highlight": "Destacado de estadísticas",
    "Library status colors": "Colores de estado de la Biblioteca",
    "Clear": "Borrar",
    "Must be 6 hex digits": "Debe tener 6 dígitos hexadecimales",
    # share
    "Could not create share image": "No se pudo crear la imagen para compartir",
    "Copied share image to clipboard": "Imagen para compartir copiada",
    "Sharing images isn't supported on this device": "Compartir imágenes no está disponible en este dispositivo",
    "Film": "Película",
    "TV Show": "Serie",
    # per-rewatch rating history dialog
    "Rating history": "Historial de valoraciones",
    "Unrated": "Sin valorar",
    "Could not load rating history": "No se pudo cargar el historial de valoraciones",
    "Could not save rating. Please try again.": "No se pudo guardar la valoración. Inténtalo de nuevo.",
    "Something went wrong": "Algo salió mal",
    "The server is busy, please try again": "El servidor está ocupado, inténtalo de nuevo",
    "Your session has ended. Please try again.": "Tu sesión ha terminado. Inténtalo de nuevo.",
    "{version} · build {build} · {channel}": "{version} · compilación {build} · {channel}",
    "The server returned an error (HTTP {status}). Please try again.": (
        "El servidor devolvió un error (HTTP {status}). Inténtalo de nuevo."
    ),
    "Connection lost, retrying…": "Conexión perdida, reintentando…",
    "Could not load seasons {seasons} to check earlier episodes. Try again.": (
        "No se pudieron cargar las temporadas {seasons} para revisar los episodios anteriores. Inténtalo de nuevo."
    ),
    "This item couldn't be shown": "No se pudo mostrar este elemento",
    "Couldn't load more. Tap to retry": "No se pudo cargar más. Toca para reintentar",
    # Profile → About: build, licenses and links
    "Made by Breren": "Hecho por Breren",
    "Third-party licenses": "Licencias de terceros",
    "Report a problem": "Informar de un problema",
    "Every package in the app, with its license": "Cada paquete de la app con su licencia",
    "License": "Licencia",
    "App code (Python)": "Código de la app (Python)",
    "Engine and plugins (Flutter/Dart)": "Motor y complementos (Flutter/Dart)",
    "Could not load the license text.": "No se pudo cargar el texto de la licencia.",
    "Unknown": "Desconocida",
    "Sideloaded APK": "APK instalado a mano",
    "Google Play": "Google Play",
    "Web": "Web",
    "Built from source": "Compilado desde el código",
    # when something was watched (item 52)
    "Watched {moment}": "Visto el {moment}",
    "Add the date you watched it": "Añade la fecha en que lo viste",
    "Change the date": "Cambiar la fecha",
    "That moment hasn't come yet": "Ese momento aún no ha llegado",
    "Could not change the date. Please try again.": "No se pudo cambiar la fecha. Inténtalo de nuevo.",
    # where something was watched (item 53)
    "Where?": "¿Dónde?",
    "Cinema": "Cine",
    "TV": "TV",
    "Disc": "Disco",
    "File": "Archivo",
    "Other": "Otro",
    "Streaming": "Streaming",
    "Where you watched it": "Dónde lo viste",
    "Screen": "Pantalla",
    "Platform": "Plataforma",
    "Computer": "Ordenador",
    "Tablet": "Tableta",
    "Phone": "Móvil",
    "Pirated": "Pirata",
    "TV channel": "Canal de TV",
    "Search platforms": "Buscar plataformas",
    "1 vote": "1 voto",
    "{count} votes": "{count} votos",
    "Could not load the services": "No se pudieron cargar los servicios",
    "Could not save where you watched it. Please try again.": (
        "No se pudo guardar dónde lo viste. Inténtalo de nuevo."
    ),
    # error details the server sends (i18n/server_details.py)
    "That file is too large to import.": "El archivo es demasiado grande para importarlo.",
    "Another import is still running. Try again when it has finished.": (
        "Todavía hay una importación en curso. Inténtalo de nuevo cuando termine."
    ),
    "There is no rewatch to undo.": "No hay ninguna repetición que deshacer.",
    "Films and books have no seasons or episodes.": "Las películas y los libros no tienen temporadas ni episodios.",
    "This title is already in your library. Refresh and try again.": (
        "Este título ya está en tu biblioteca. Actualiza y vuelve a intentarlo."
    ),
    "This file is damaged and can't be read.": "Este archivo está dañado y no se puede leer.",
    "This file is damaged: it holds the same file twice.": (
        "Este archivo está dañado: contiene dos veces el mismo archivo."
    ),
    (
        "You already have {title} in your library under that catalog match. Remove one of the two "
        "duplicate entries instead."
    ): (
        "Ya tienes {title} en tu biblioteca con esa coincidencia del catálogo. Elimina una de las dos "
        "entradas duplicadas."
    ),
    "That was deleted meanwhile.": "Eso se eliminó entretanto.",
    "Temporary server error, please retry": ("Error temporal del servidor. Inténtalo de nuevo."),
    "A value in the request is out of range or otherwise unstorable for its field": (
        "Un valor de la solicitud está fuera de rango o no se puede guardar en su campo."
    ),
    "`from` must not be after `to`": "`from` no puede ser posterior a `to`",
    "A show needs a season and an episode": "Una serie necesita una temporada y un episodio",
    "Admin panel not configured: grant an account a role with `uv run admin-grant <username> admin`": (
        "El panel de administración no está configurado: da un rol a una cuenta con "
        "`uv run admin-grant <username> admin`"
    ),
    "Already verified": "Ya está verificada",
    "An export is already in progress": "Ya hay una exportación en curso",
    "Could not read that image file": "No se pudo leer ese archivo de imagen",
    "Current password is incorrect": "La contraseña actual no es correcta",
    "Email already confirmed": "El correo ya está confirmado",
    "Your email is already confirmed. Change it from your profile": (
        "El correo ya está confirmado. Cámbialo desde tu perfil"
    ),
    "Email already taken": "Ese correo ya está en uso",
    "Entry is already linked to a catalog title": "La entrada ya está vinculada a un título del catálogo",
    "That file is too large (over {mb} MB)": "El archivo es demasiado grande (más de {mb} MB)",
    "Incorrect username or password": "Nombre de usuario o contraseña incorrectos",
    "Invalid admin API token": "El token de la API de administración no es válido",
    "Invalid or expired token": "Token no válido o caducado",
    "item_ids must contain every item in this list exactly once": (
        "item_ids debe contener cada elemento de esta lista exactamente una vez"
    ),
    "Mark this episode watched before rewatching it": "Marca este episodio como visto antes de volver a verlo",
    "Mark this title as finished before rewatching it": "Marca este título como terminado antes de volver a verlo",
    "No export ready for this account": "No hay ninguna exportación lista para esta cuenta",
    "No ranking metrics configured": "No hay métricas de clasificación configuradas",
    "Not authenticated": "No has iniciado sesión",
    "Not found": "No encontrado",
    "Not on the reviewer whitelist": "No estás en la lista de reseñadores",
    "Only a TV show has episodes": "Solo las series tienen episodios",
    "Only a TV show has seasons": "Solo las series tienen temporadas",
    "Parent comment is not in this thread": "El comentario al que respondes no está en este hilo",
    "Parent comment not found": "No se encontró el comentario al que respondes",
    "Premium required for background image": "Necesitas Premium para la imagen de fondo",
    "Premium subscription required": "Necesitas una suscripción Premium",
    "Profile style is currently disabled": "El estilo del perfil está desactivado ahora mismo",
    "Ranking is currently disabled": "La clasificación está desactivada ahora mismo",
    "This premium feature is currently disabled": "Esta función premium está desactivada ahora mismo",
    "Reply nesting limit reached": "Has llegado al límite de respuestas anidadas",
    "Request body too large": "La petición es demasiado grande",
    "Rewatch event not found": "No se encontró la repetición",
    "season and episode must be given together": "La temporada y el episodio deben ir juntos",
    "Session expired": "La sesión ha caducado",
    "Session expired. Reload the register page": "La sesión ha caducado. Recarga la página de registro",
    "Streaming services are unavailable right now": "Los servicios de streaming no están disponibles ahora mismo",
    "That image is too large": "Esa imagen es demasiado grande",
    "That title was just linked by another request. Refresh and try again": (
        "Otra petición acaba de vincular ese título. Recarga e inténtalo de nuevo"
    ),
    "This account has been banned": "Esta cuenta ha sido expulsada",
    "This account is suspended": "Esta cuenta está suspendida",
    "Title already in this list": "El título ya está en esta lista",
    "Too many failed sign-in attempts. Please try again later.": (
        "Demasiados intentos de inicio de sesión fallidos. Inténtalo más tarde."
    ),
    "Too many imports running right now. Please try again shortly.": (
        "Hay demasiadas importaciones en curso ahora mismo. Inténtalo de nuevo en breve."
    ),
    "The import could not be started. Please try again shortly.": (
        "No se pudo iniciar la importación. Inténtalo de nuevo en breve."
    ),
    "Too many new images": "Demasiadas imágenes nuevas",
    "No book with that ISBN": "No hay ningún libro con ese ISBN",
    "That edition belongs to another book": "Esa edición pertenece a otro libro",
    "Not a valid ISBN": "No es un ISBN válido",
    "Too many open event streams": "Hay demasiadas conexiones de eventos abiertas",
    "Too many resend requests. Please wait before trying again.": (
        "Demasiadas solicitudes de reenvío. Espera antes de volver a intentarlo."
    ),
    "Turnstile is not configured": "Turnstile no está configurado",
    "Unknown confirmation purpose": "Motivo de confirmación desconocido",
    "Unrecognized export file": "No se reconoce el archivo de exportación",
    "User not found": "No se encontró el usuario",
    "Username already taken": "Ese nombre de usuario ya está en uso",
    "Checking…": "Comprobando…",
    "Available": "Disponible",
    "Taken": "Ya está en uso",
    "Username must not contain @": "El nombre de usuario no puede llevar @",
    "Username must not contain invisible or control characters": (
        "El nombre de usuario no puede llevar caracteres invisibles ni de control"
    ),
    "Username must not mix alphabets, such as Latin with Cyrillic or Greek": (
        "El nombre de usuario no puede mezclar alfabetos, como el latino con el cirílico o el griego"
    ),
    "Verification requests are currently disabled": "Las solicitudes de verificación están desactivadas ahora mismo",
    "Watch every aired episode of this season before rating it": (
        "Mira todos los episodios emitidos de esta temporada antes de valorarla"
    ),
    "You already reviewed this title. Edit your existing review instead": (
        "Ya hiciste una reseña de este título. Edita la que ya tienes"
    ),
    "You already saved this title": "Ya guardaste este título",
    "You can't block yourself": "No puedes bloquearte a ti mismo",
    "You can't report your own comment": "No puedes denunciar tu propio comentario",
    "You can't report your own review": "No puedes denunciar tu propia reseña",
    "You can't report yourself": "No puedes denunciarte a ti mismo",
    "You cannot follow yourself": "No puedes seguirte a ti mismo",
    "e.g. https://api.example.org": "p. ej. https://api.example.org",
    "Use an https:// address": "Usa una dirección https://",
    "An older copy of Renar is installed in {folder}.": "Hay una copia más antigua de Renar instalada en {folder}.",
    "Remove the old copy": "Quitar la copia antigua",
    "The old copy in {folder} was removed.": "Se quitó la copia antigua en {folder}.",
    "No permission to remove the old copy, so nothing changed.": (
        "No hay permiso para quitar la copia antigua, así que no cambió nada."
    ),
    "The old copy's uninstaller stopped, so it wasn't removed.": (
        "El desinstalador de la copia antigua se detuvo, así que no se quitó."
    ),
    "The old copy is already gone.": "La copia antigua ya no está.",
    "Couldn't start the old copy's uninstaller, so nothing changed.": (
        "No se pudo iniciar el desinstalador de la copia antigua, así que no cambió nada."
    ),
    "Renar {version} was not installed": "Renar {version} no se instaló",
    "The update wasn't installed, so Renar is unchanged. Get the new version from the releases page.": (
        "La actualización no se instaló, así que Renar no cambió. Consigue la nueva versión en "
        "la página de publicaciones."
    ),
    "Releases": "Publicaciones",
    # TODO 78: renar-backend's catalog, title and export texts
    "The book catalog is unavailable": "El catálogo de libros no está disponible",
    "The film catalog is unavailable": "El catálogo de películas y series no está disponible",
    "The film catalog is not configured": "El catálogo de películas y series no está configurado",
    "The image catalog is unavailable": "El catálogo de imágenes no está disponible",
    "Adaptations are unavailable right now": "Las adaptaciones no están disponibles ahora",
    "Not a catalog picture": "No es una imagen del catálogo",
    "That title is not a catalog match for this entry": "Ese título no coincide con el catálogo para esta entrada",
    "Only a book has editions": "Solo un libro tiene ediciones",
    "Only a series has seasons": "Solo una serie tiene temporadas",
    "Only a series has stills": "Solo una serie tiene imágenes de episodio",
    "A book has no credits": "Un libro no tiene créditos",
    "That title is of another media type": "Ese título es de otro tipo de medio",
    "Provide title_id, or media_type and title": "Indica un título o su identificador, o el tipo de medio y el título",
    "This export is from an older version of Renar and can't be imported": (
        "Esta exportación es de una versión anterior de Renar y no se puede importar"
    ),
    # server answers, and singular forms of counted lines
    "You must accept the Terms of Service": "Tienes que aceptar los Términos del servicio",
    "We couldn't verify that you're human. Please try "
    "again": "No se pudo verificar que eres humano. Inténtalo de nuevo",
    "An invite code is required to register": "Necesitas un código de invitación para registrarte",
    "Invalid invite code": "El código de invitación no es válido",
    "Invite code has expired": "El código de invitación ha caducado",
    "Invite code has been fully used": "El código de invitación ya se ha usado todas las veces",
    "Username or email already taken": "Ese nombre de usuario o correo ya está en uso",
    "No confirmation is pending": "No hay ninguna confirmación pendiente",
    "That code has expired. Request a new one": "El código ha caducado. Pide uno nuevo",
    "Too many attempts. Request a new code": "Demasiados intentos. Pide un código nuevo",
    "Incorrect code": "Código incorrecto",
    "Premium required for this theme": "Necesitas Premium para este tema",
    "Premium required for this progress style": "Necesitas Premium para este estilo de progreso",
    "Premium required for this episode label style": "Necesitas Premium para este estilo de etiqueta de episodio",
    "A book has no seasons": "Un libro no tiene temporadas",
    "A book has no artwork": "Un libro no tiene imágenes",
    "A book has no stills": "Un libro no tiene imágenes de episodio",
    "That date is before 1900": "Esa fecha es anterior a 1900",
    "That date is in the future": "Esa fecha está en el futuro",
    "A rewatch can't be before the first watch": "Una repetición no puede ser anterior al primer visionado",
    "The first watch can't be after a rewatch": "El primer visionado no puede ser posterior a una repetición",
    "Too many requests. Please wait a moment and try again.": (
        "Demasiadas peticiones. Espera un momento e inténtalo de nuevo."
    ),
    "A list holds at most {max} titles": "Una lista tiene como máximo {max} títulos",
    "S{season}E{episode} has not aired yet (air date: {date})": (
        "T{season}E{episode} aún no se ha emitido (fecha de emisión: {date})"
    ),
    "You already have a ready export. You can request a new one later.": (
        "Ya tienes una exportación lista. Puedes pedir otra más tarde."
    ),
    "This looks like a {found} export, not {claimed}.": "Esto parece una exportación de {found}, no de {claimed}.",
    "This account will be permanently deleted in 1 day.": "Esta cuenta se eliminará definitivamente en un día.",
    "Camera access was refused. Allow it in the system settings, or type the ISBN.": (
        "Se ha rechazado el acceso a la cámara. Permítelo en los ajustes del sistema o escribe el ISBN."
    ),
    "Books, their editions and covers come from Open Library, run by the Internet Archive.": (
        "Los libros, sus ediciones y sus portadas vienen de Open Library, del Internet Archive."
    ),
    "Which films and series are based on which books comes from Wikidata.": (
        "Qué películas y series se basan en qué libros viene de Wikidata."
    ),
    "ren: journey · -ar: vessel": "ren: viaje · -ar: vasija",
    "Could not refresh the list": "No se pudo actualizar la lista",
    "The password must have at least {n} characters": "La contraseña debe tener al menos {n} caracteres",
    "That password is too long": "Esa contraseña es demasiado larga",
    "The username must have at least {n} characters": "El nombre de usuario debe tener al menos {n} caracteres",
    "The username must have at most {n} characters": "El nombre de usuario puede tener como máximo {n} caracteres",
    "Notes can have at most {n} characters": "Las notas pueden tener como máximo {n} caracteres",
    "That e-mail address is not valid": "Esa dirección de correo no es válida",
    "Could not unmark season(s) {seasons}. Please try again": (
        "No se pudieron desmarcar las temporadas {seasons}. Inténtalo de nuevo"
    ),
    # why an import is refused or stopped
    "This file has too many titles to import: 100,000 is the most.": (
        "Este archivo tiene demasiados títulos para importarlo: el máximo son 100 000."
    ),
    "This file has too many comments to import: 20,000 is the most.": (
        "Este archivo tiene demasiados comentarios para importarlo: el máximo son 20 000."
    ),
    "The import took too long and was stopped. What it had imported by then is kept.": (
        "La importación tardó demasiado y se detuvo. Lo que ya se había importado se conserva."
    ),
    "The upload took too long. Please try again on a faster connection.": (
        "La subida tardó demasiado. Inténtalo de nuevo con una conexión más rápida."
    ),
    "This account no longer exists.": "Esta cuenta ya no existe.",
    "The server restarted during the import. Please start it again.": (
        "El servidor se reinició durante la importación. Vuelve a empezarla."
    ),
}

EO = {
    "That file is empty": "Tiu dosiero estas malplena",
    "{eps}/{total} episode · {pct}%": "{eps}/{total} epizodo · {pct}%",
    "That was the last episode known so far": "Tio estis la lasta ĝis nun konata epizodo",
    # library
    "Refresh": "Reŝargi",
    # days of the week
    "Monday": "lundo",
    "Tuesday": "mardo",
    "Wednesday": "merkredo",
    "Thursday": "ĵaŭdo",
    "Friday": "vendredo",
    "Saturday": "sabato",
    "Sunday": "dimanĉo",
    "Mon": "lun",
    "Tue": "mar",
    "Wed": "mer",
    "Thu": "ĵaŭ",
    "Fri": "ven",
    "Sat": "sab",
    "Sun": "dim",
    # lists and notifications
    "Delete all notifications?": "Ĉu forigi ĉiujn sciigojn?",
    "Move up": "Movi supren",
    "Move down": "Movi malsupren",
    # comments and menus
    "Delete this comment?": "Ĉu forigi ĉi tiun komenton?",
    "Delete your review?": "Ĉu forigi vian recenzon?",
    "This can't be undone.": "Tio ne estas malfarebla.",
    "More options": "Pliaj opcioj",
    # stats
    "Total watch time": "Tuta spektotempo",
    # confirmations and title screen
    "Unmark the whole season?": "Ĉu malmarki la tutan sezonon?",
    "Unmark the whole show?": "Ĉu malmarki la tutan serion?",
    "Its episodes lose their watch dates, ratings and rewatches.": (
        "Ĝiaj epizodoj perdas siajn spektodatojn, taksojn kaj rerigardojn."
    ),
    "Unmark": "Malmarki",
    "{n} min": "{n} min",
    "~{n} min/ep": "~{n} min/ep.",
    # rewatch history
    "Remove this rewatch?": "Ĉu forigi ĉi tiun rerigardon?",
    # episode screen
    "Could not load what you have watched": "Ne eblis ŝargi tion, kion vi jam spektis",
    # sign-up verification
    "Try again": "Provi denove",
    "The verification took too long": "La kontrolo daŭris tro longe",
    # reviews
    "Could not load reviews": "Ne eblis ŝargi la recenzojn",
    "Edit review": "Redakti recenzon",
    "No reviews yet": "Ankoraŭ neniuj recenzoj",
    "Reviews": "Recenzoj",
    "Review": "Recenzo",
    "Write a review": "Skribi recenzon",
    "Write your review…": "Skribu vian recenzon…",
    # custom lists
    "1 title": "1 titolo",
    "Add to list": "Aldoni al listo",
    "Add to list…": "Aldoni al listo…",
    'Added to "{name}"': 'Aldonita al "{name}"',
    "Could not load list": "Ne eblis ŝargi la liston",
    "Could not load lists": "Ne eblis ŝargi la listojn",
    "Delete list?": "Forigi liston?",
    "List": "Listo",
    "My Lists": "Miaj listoj",
    "Name is required": "Nomo estas deviga",
    "New list": "Nova listo",
    "New list…": "Nova listo…",
    "No lists yet": "Ankoraŭ neniuj listoj",
    "Rename": "Alinomi",
    "Rename list": "Alinomi liston",
    "This list is empty": "Ĉi tiu listo estas malplena",
    'This removes "{name}". The titles in it stay in your library.': (
        'Ĉi tio forigas "{name}". La titoloj en ĝi restas en via biblioteko.'
    ),
    "Your custom collections of titles": "Viaj propraj kolektoj de titoloj",
    "{n} titles": "{n} titoloj",
    # navigation
    "Library": "Biblioteko",
    "Explore": "Esplori",
    "Upcoming": "Venontaj",
    "Stats": "Statistikoj",
    "Profile": "Profilo",
    # auth
    "Username or email": "Uzantnomo aŭ retpoŝto",
    "Password": "Pasvorto",
    "Server": "Servilo",
    "e.g. http://192.168.0.50:8000 from your phone": "ekz. http://192.168.0.50:8000 el via poŝtelefono",
    "Fill in both fields": "Plenigu ambaŭ kampojn",
    "Cannot reach {url}. Check the server address": "Ne eblas atingi {url}. Kontrolu la servilan adreson",
    "Your films, shows & books in one place": "Viaj filmoj, serioj kaj libroj en unu loko",
    "Log in": "Ensaluti",
    "No account? Register": "Ĉu sen konto? Registriĝu",
    "{n} more taps to reveal server settings": "{n} pliaj tuŝoj por montri la servilajn agordojn",
    "{n} more tap to reveal server settings": "{n} plia tuŝo por montri la servilajn agordojn",
    "{n} more taps to hide server settings": "{n} pliaj tuŝoj por kaŝi la servilajn agordojn",
    "{n} more tap to hide server settings": "{n} plia tuŝo por kaŝi la servilajn agordojn",
    "Username": "Uzantnomo",
    "Email": "Retpoŝto",
    "Password (min 8 chars)": "Pasvorto (almenaŭ 8 signoj)",
    "Invite code": "Invita kodo",
    "Registration is currently closed": "Registriĝo estas nuntempe fermita",
    "Fill in all fields": "Plenigu ĉiujn kampojn",
    "Verifying you're human…": "Kontrolante ke vi ne estas roboto…",
    "Verified: you're human": "Konfirmite: vi ne estas roboto",
    "Open verification": "Malfermi konfirmon",
    "Complete verification in the browser tab that just opened": (
        "Kompletigu la konfirmon en la retumila langeto kiu ĵus malfermiĝis"
    ),
    "Success!": "Sukcesis!",
    "Verification not complete. Try again": "Nekompleta konfirmo. Provu denove",
    "Cannot reach server. Is the backend running?": "Ne eblas atingi la servilon. Ĉu ĝi funkcias?",
    "Too many attempts. Please wait a moment and try again": (
        "Tro da provoj. Bonvolu atendi momenton kaj provu denove"
    ),
    "Access blocked. Contact support if this persists": "Aliro blokita. Kontaktu la subtenon, se tio daŭras",
    "Create account": "Krei konton",
    "Register": "Registriĝi",
    "Back to login": "Reen al ensaluto",
    "Wrong authenticator code": "Malĝusta aŭtentiga kodo",
    "An authenticator is already on for this account": "Ĉi tiu konto jam havas ŝaltitan aŭtentigilon",
    "Start the authenticator set-up again": "Rekomencu la agordon de la aŭtentigilo",
    "An account with a role must keep its authenticator": "Konto kun rolo devas konservi sian aŭtentigilon",
    "This account has no authenticator": "Ĉi tiu konto ne havas aŭtentigilon",
    "Recovery codes": "Restaŭraj kodoj",
    (
        "Each of these codes signs you in once if you lose your authenticator. Keep them somewhere safe: they are "
        "shown only now."
    ): (
        "Ĉiu el ĉi tiuj kodoj ensalutigas vin unufoje, se vi perdas vian aŭtentigilon. Konservu ilin sekure: ili "
        "montriĝas nur nun."
    ),
    "Copy": "Kopii",
    "I saved them": "Mi konservis ilin",
    "Turn on": "Ŝalti",
    "Code": "Kodo",
    "Scan this QR code with your authenticator app, or type the key into it, then enter the 6-digit code it shows.": (
        "Skanu ĉi tiun QR-kodon per via aŭtentiga aplikaĵo, aŭ tajpu la ŝlosilon en ĝin, poste enigu la 6-ciferan "
        "kodon, kiun ĝi montras."
    ),
    "Sign in": "Ensaluti",
    "Enter the 6-digit code from your authenticator app, or one of your recovery codes.": (
        "Enigu la 6-ciferan kodon el via aŭtentiga aplikaĵo, aŭ unu el viaj restaŭraj kodoj."
    ),
    "Authenticator code": "Aŭtentiga kodo",
    "Set up an authenticator": "Agordu aŭtentigilon",
    "Your account needs an authenticator before it can sign in.": (
        "Via konto bezonas aŭtentigilon antaŭ ol ĝi povas ensaluti."
    ),
    "This sign-in has expired; sign in again": "Ĉi tiu ensaluto eksvalidiĝis; ensalutu denove",
    "Authenticator: off": "Aŭtentigilo: malŝaltita",
    "Authenticator: on": "Aŭtentigilo: ŝaltita",
    "Enter your password to set up an authenticator.": "Enigu vian pasvorton por agordi aŭtentigilon.",
    "Enter your current password": "Enigu vian nunan pasvorton",
    "Turn it on and signing in asks for a code from your authenticator app after the password.": (
        "Ŝaltu ĝin, kaj ensaluto petos kodon el via aŭtentiga aplikaĵo post la pasvorto."
    ),
    "New recovery codes": "Novaj restaŭraj kodoj",
    "Your account needs it, so it can't be turned off.": "Via konto bezonas ĝin, do ĝi ne povas esti malŝaltita.",
    "Turn off": "Malŝalti",
    "Enter a current code from your authenticator app": "Enigu aktualan kodon el via aŭtentiga aplikaĵo",
    "{n} recovery codes left": "Restas {n} restaŭraj kodoj",
    "1 recovery code left": "Restas 1 restaŭra kodo",
    "Security": "Sekureco",
    "Ask for a code from an authenticator app when signing in": "Peti kodon el aŭtentiga aplikaĵo dum ensaluto",
    "Back": "Reen",
    "Please log in again to continue.": "Bonvolu ensaluti denove por daŭrigi.",
    "6-digit code": "6-cifera kodo",
    "We sent a confirmation code to your email.": "Ni sendis konfirman kodon al via retpoŝto.",
    "Enter the 6-digit code": "Enigu la 6-ciferan kodon",
    "Now check your new email address for another code.": "Nun kontrolu vian novan retpoŝtadreson por alia kodo.",
    "A new code was sent to your new email address": "Nova kodo estis sendita al via nova retpoŝtadreso",
    "Your email is changed. Log in with the new one.": "Via retpoŝtadreso estas ŝanĝita. Ensalutu per la nova.",
    "A new code has been sent": "Nova kodo estis sendita",
    "Resend code": "Resendi kodon",
    "Resend code ({seconds}s)": "Resendi kodon ({seconds}s)",
    "Wait {seconds}s to resend": "Atendu {seconds}s por resendi",
    "Send code": "Sendi kodon",
    "Not {username}? Sign out": "Ne {username}? Elsaluti",
    "Confirm your email": "Konfirmu vian retpoŝton",
    "Confirm": "Konfirmi",
    "We sent a code to {email}": "Ni sendis kodon al {email}",
    "This code is no longer valid. Send a new one below.": ("Ĉi tiu kodo ne plu validas. Sendu novan malsupre."),
    "Request a new code below to confirm your email.": ("Petu novan kodon malsupre por konfirmi vian retpoŝtadreson."),
    "Wrong email? Edit": "Malĝusta retpoŝto? Redakti",
    "Edit email address": "Redakti retpoŝtadreson",
    "Enter an email address": "Enigu retpoŝtadreson",
    "Your account has been created and you can already log in, but you have {days} days to confirm your email. "
    "After that you won't be able to log in until you confirm, and an unconfirmed account is deleted after "
    "{cleanup_days} days.": (
        "Via konto jam estas kreita kaj vi jam povas ensaluti, sed vi havas {days} tagojn por konfirmi "
        "vian retpoŝton. Post tio vi ne povos ensaluti ĝis vi konfirmos ĝin, kaj nekonfirmita konto "
        "estas forigita post {cleanup_days} tagoj."
    ),
    "You have {days} days left to confirm your email, or you won't be able to log in. Unconfirmed "
    "accounts are deleted after {cleanup_days} days.": (
        "Restas al vi {days} tagoj por konfirmi vian retpoŝton, alie vi ne povos ensaluti. Nekonfirmitaj "
        "kontoj estas forigitaj post {cleanup_days} tagoj."
    ),
    "Your account exists, but the {days}-day grace period to confirm your email has passed, so you "
    "can't log in until you confirm it. Unconfirmed accounts are deleted after {cleanup_days} days.": (
        "Via konto ekzistas, sed la {days}-taga gracperiodo por konfirmi vian retpoŝton jam pasis, do "
        "vi ne povas ensaluti ĝis vi konfirmos ĝin. Nekonfirmitaj kontoj estas forigitaj post "
        "{cleanup_days} tagoj."
    ),
    "Your email doesn't have to be confirmed. You can verify it here anytime, but there's no obligation to.": (
        "Via retpoŝto ne bezonas konfirmon. Vi povas kontroli ĝin ĉi tie iam ajn, sed estas neniu devigo fari tion."
    ),
    "Verify email": "Kontroli retpoŝton",
    "Account deletion pending": "Forigo de konto pritraktata",
    "Account scheduled for deletion. You can cancel any time before then": (
        "Konto planita por forigo. Vi povas nuligi tion iam ajn antaŭe"
    ),
    "Confirm your email address": "Konfirmu vian retpoŝtadreson",
    "Dismiss": "Fermi",
    "Optional, with no obligation to confirm": "Nedeviga: vi ne devas konfirmi",
    "This account is scheduled for permanent deletion.": "Ĉi tiu konto estas planita por porĉiama forigo.",
    "This account will be permanently deleted in {days} days.": (
        "Ĉi tiu konto estos porĉiame forigita post {days} tagoj."
    ),
    "Press back again to exit": "Premu reen denove por eliri",
    # statuses & feed verbs
    "Planned": "Planita",
    "In progress": "Daŭranta",
    "Paused": "Paŭzita",
    "Finished": "Finita",
    "Recent activity": "Lastatempa aktiveco",
    "Dropped": "Forlasita",
    "All": "Ĉio",
    "wants to watch": "volas spekti",
    "is watching": "spektas",
    "paused": "paŭzigis",
    "finished": "finis",
    "dropped": "forlasis",
    # show production status
    "Airing": "Elsendata",
    "Ended": "Finiĝinta",
    "Canceled": "Nuligita",
    "In production": "En produktado",
    # season/episode air status
    "Unaired": "Neelsendita",
    "Aired": "Elsendita",
    "Airs on {date}": "Elsendiĝos la {date}",
    # shared
    "Cancel": "Nuligi",
    "Save": "Konservi",
    "Remove rating": "Forigi takson",
    "Close": "Fermi",
    "Cannot reach server": "Ne eblas atingi la servilon",
    "Films": "Filmoj",
    "TV Shows": "Serioj",
    "Status": "Stato",
    "Notifications": "Sciigoj",
    # library
    "Search your library…": "Serĉu en via biblioteko…",
    "Search films & shows…": "Serĉi filmojn kaj seriojn…",
    "Books": "Libroj",
    "Search films, shows & books…": "Serĉi filmojn, seriojn kaj librojn…",
    "Rating": "Takso",
    "Notes": "Notoj",
    "Enter a rating from 1 to 100": "Skribu takson de 1 ĝis 100",
    "Allow the camera to read the ISBN barcode on a book": ("Permesu al la fotilo legi la ISBN-strekkodon de libro"),
    "Look up": "Serĉi",
    "Scan barcode": "Skani strekkodon",
    "Scan a book's barcode": "Skanu la strekkodon de libro",
    "Point the camera at the barcode on the back of the book": (
        "Direktu la fotilon al la strekkodo sur la dorso de la libro"
    ),
    "Couldn't scan the barcode": "Ne eblis legi la strekkodon",
    "Search by title": "Serĉi laŭ titolo",
    "That's not a book barcode": "Tio ne estas strekkodo de libro",
    "Type the ISBN": "Tajpu la ISBN",
    "Light on or off": "Ŝalti aŭ malŝalti la lumon",
    "Use this edition": "Uzi ĉi tiun eldonon",
    "Choose your edition": "Elektu vian eldonon",
    "Edition: {details}": "Eldono: {details}",
    "No editions listed": "Neniu eldono listiĝas",
    "Other languages": "Aliaj lingvoj",
    "Show more": "Montri pli",
    "{n} pages (your count)": "{n} paĝoj (mia kalkulo)",
    "1 page (your count)": "1 paĝo (mia kalkulo)",
    "Guessed": "Supozita",
    "Scanned": "Skanita",
    "On screen": "Sur ekrano",
    "Based on the book": "Bazita sur la libro",
    "Based on part of this book": "Bazita sur parto de ĉi tiu libro",
    "Based on the full work": "Bazita sur la tuta verko",
    "Also a film": "Ankaŭ filmo",
    "Also a series": "Ankaŭ serio",
    "Also on screen": "Ankaŭ sur ekrano",
    "In your library": "En via biblioteko",
    "Books read": "Legitaj libroj",
    "Reading now": "Nun legante",
    "Pages read": "Legitaj paĝoj",
    "Book": "Libro",
    "Want to read": "Volas legi",
    "Reading": "Legante",
    "Read": "Legita",
    "wants to read": "volas legi",
    "is reading": "legas",
    "finished reading": "finlegis",
    "Page": "Paĝo",
    "pages": "paĝoj",
    "{n} pages": "{n} paĝoj",
    "{n} page": "{n} paĝo",
    "My edition": "Mia eldono",
    "Enter a page number": "Skribu paĝnumeron",
    "Page {n} of {total}": "Paĝo {n} el {total}",
    "Page {n}": "Paĝo {n}",
    "p. {n}/{total}": "p. {n}/{total}",
    "+10": "+10",
    "+25": "+25",
    "Page {n} of {total} · {percent}%": "Paĝo {n} el {total} · {percent}%",
    "Your library is empty": "Via biblioteko estas malplena",
    "Explore to find movies and shows to track.": "Esploru por trovi filmojn kaj seriojn por sekvi.",
    "No matches for this filter": "Neniuj rezultoj por ĉi tiu filtrilo",
    "Try a different tab, or clear the filters to see your whole library.": (
        "Provu alian langeton, aŭ forigu la filtrilojn por vidi vian tutan bibliotekon."
    ),
    "Clear filters": "Forigi filtrilojn",
    "Clear search": "Forigi serĉon",
    'Search Explore for "{query}"': 'Serĉi "{query}" en Esplori',
    "Favorite": "Ŝatata",
    "Unfavorite": "Forigi el ŝatataj",
    "Edit": "Redakti",
    "Open link": "Malfermi ligilon",
    "Already in your library": "Jam en via biblioteko",
    "Delete": "Forigi",
    "Watched next episode": "Spektis la sekvan epizodon",
    "Episodes watched": "Spektitaj epizodoj",
    "Show favorites only": "Montri nur ŝatatajn",
    # explore
    'Added "{title}" to your library': '"{title}" aldonita al via biblioteko',
    "Add to library": "Aldoni al la biblioteko",
    "Trending": "Furoraĵoj",
    "Popular": "Popularaj",
    # upcoming
    "TODAY": "HODIAŬ",
    "1 DAY": "1 TAGO",
    "{n} DAYS": "{n} TAGOJ",
    "{n} WK": "{n} SEM.",
    "{n} WKS": "{n} SEM.",
    "{n} MO": "{n} MON.",
    "{n} MOS": "{n} MON.",
    "Film release": "Premiero de la filmo",
    "Nothing upcoming.\nShows you track will appear here when new episodes are scheduled.": (
        "Nenio venonta.\nSerioj, kiujn vi sekvas, aperos ĉi tie kiam novaj epizodoj estos planitaj."
    ),
    "Load older": "Ŝargi pli malnovajn",
    "Loading…": "Ŝargante…",
    # stats
    "Could not load stats": "Ne eblis ŝargi la statistikojn",
    "TOTAL WATCH TIME": "TUTA SPEKTOTEMPO",
    "y": "j",
    "mo": "mo",
    "d": "t",
    "h": "h",
    "m": "min",
    "Overview": "Resumo",
    "Films watched": "Spektitaj filmoj",
    "Shows completed": "Finitaj serioj",
    "Watching now": "Nun spektataj",
    "Avg rating": "Meza takso",
    "Activity": "Agado",
    "Eps · 7 days": "Ep. · 7 tagoj",
    "Eps · 30 days": "Ep. · 30 tagoj",
    "Current streak": "Nuna sinsekvo",
    "Longest streak": "Plej longa sinsekvo",
    "Most active day: {day}": "Plej aktiva tago: {day}",
    "Most watched shows": "Plej spektataj serioj",
    # title & episode pages
    "Details": "Detaloj",
    "Episodes {avg}/100 ({n} rated)": "Epizodoj {avg}/100 ({n} taksitaj)",
    "Combined: {score}": "Kombinita: {score}",
    'Marked "{title}" as rewatched': '"{title}" markita kiel rerigardita',
    "Tap to log a rewatch · long-press to see/remove past rewatches": (
        "Tuŝu por registri rerigardon · premu longe por vidi/forigi pasintajn rerigardojn"
    ),
    "Mark this as finished before rewatching it": "Marku ĉi tion kiel finitan antaŭ ol rerigardi ĝin",
    "Watch this episode before rewatching it": "Spektu ĉi tiun epizodon antaŭ ol rerigardi ĝin",
    "No rewatches yet": "Ankoraŭ neniuj rerigardoj",
    "Could not load rewatches": "Ne eblis ŝargi la rerigardojn",
    "Remove this rewatch": "Forigi ĉi tiun rerigardon",
    "Could not remove that rewatch. Please try again.": "Ne eblis forigi tiun rerigardon. Bonvolu reprovi.",
    "Rewatch": "Rerigardi",
    "{n}×": "{n}×",
    "Episodes": "Epizodoj",
    "This show isn't linked to the catalog, so episodes and poster are unavailable.": (
        "Ĉi tiu serio ne estas ligita al la katalogo, do epizodoj kaj afiŝo ne disponeblas."
    ),
    "Link to catalog": "Ligi al katalogo",
    "Search": "Serĉi",
    "No matches found": "Neniuj rezultoj troviĝis",
    'Linked to "{title}"': 'Ligita al "{title}"',
    "Season": "Sezono",
    "{name} · {n} eps": "{name} · {n} ep.",
    "{name} · {n} ep": "{name} · {n} ep.",
    "{n} episodes": "{n} epizodoj",
    "1 episode": "1 epizodo",
    "1 season": "1 sezono",
    "Could not load episodes": "Ne eblis ŝargi la epizodojn",
    "Mark watched": "Marki kiel spektita",
    "Tap to unmark · long-press to log a rewatch": "Tuŝu por malmarki · premu longe por registri rerigardon",
    "Tap to undo last rewatch · long-press to log another": (
        "Tuŝu por malfari la lastan rerigardon · premu longe por registri alian"
    ),
    "Rate": "Taksi",
    "Rating removed": "Takso forigita",
    "Your rating": "Via takso",
    "Your rating: {rating}/100": "Via takso: {rating}/100",
    "Rate {name}": "Taksi {name}",
    "Mark season watched": "Marki la sezonon kiel spektita",
    "Unmark season as watched": "Malmarki la sezonon kiel spektita",
    "Mark whole show watched": "Marki la tutan serion kiel spektita",
    "Unmark whole show as watched": "Malmarki la tutan serion kiel spektita",
    "Mark earlier episodes too?": "Ĉu marki ankaŭ la antaŭajn epizodojn?",
    "You skipped {count} unwatched episode(s) before this one. Mark them as watched as well?": (
        "Vi preterpasis {count} nespektita(j)n epizodo(j)n antaŭ ĉi tiu. Ĉu marki ilin ankaŭ kiel spektitaj?"
    ),
    "No, just this one": "Ne, nur ĉi tiun",
    "Mark them too": "Marki ilin ankaŭ",
    "Could not mark all earlier episodes. Please try again": (
        "Ne eblis marki ĉiujn antaŭajn epizodojn. Bonvolu reprovi"
    ),
    "Unmark later episodes too?": "Ĉu malmarki ankaŭ la postajn epizodojn?",
    "{count} later episode(s) are still marked watched. Unmark them as well?": (
        "{count} posta(j) epizodo(j) ankoraŭ estas markitaj kiel spektitaj. Ĉu malmarki ilin ankaŭ?"
    ),
    "Unmark them too": "Malmarki ilin ankaŭ",
    "Could not unmark all later episodes. Please try again": (
        "Ne eblis malmarki ĉiujn postajn epizodojn. Bonvolu reprovi"
    ),
    "Could not mark season(s) {seasons}. Please try again": ("Ne eblis marki la sezono(j)n {seasons}. Bonvolu reprovi"),
    "Cast & crew": "Aktoraro kaj skipo",
    "Director": "Reĝisoro",
    "Creator": "Kreinto",
    "Comments": "Komentoj",
    "{eps}/{total} episodes · {pct}%": "{eps}/{total} epizodoj · {pct}%",
    "Could not load this title": "Ne eblis ŝargi ĉi tiun titolon",
    "{seasons} seasons": "{seasons} sezonoj",
    "{start}–present": "{start}–nun",
    "{count} ratings": "{count} taksoj",
    "1 rating": "1 takso",
    "Renar · 1 rating": "Renar · 1 takso",
    "1 ep": "1 ep.",
    "1 ep · 7d · {streak}d streak": "1 ep. · 7t · sinsekvo de {streak}t",
    "New episode: {show}": "Nova epizodo: {show}",
    "{code} · {name} · aired {date}": "{code} · {name} · elsendita je {date}",
    "Renar · {count} ratings": "Renar · {count} taksoj",
    "TMDB · {count} votes": "TMDB · {count} voĉdonoj",
    "Episode": "Epizodo",
    "Season {n}": "Sezono {n}",
    "Episode {n}": "Epizodo {n}",
    "Compact": "Kompakta",
    "Abbreviated": "Mallongigita",
    "Always S01E05": "Ĉiam S01E05",
    "Rings": "Ringoj",
    "Capsule bar": "Kapsula stango",
    "Percent chips": "Procentaj ĵetonoj",
    "Full text": "Plena teksto",
    "Episode not found": "Epizodo ne trovita",
    "Guest cast": "Gastaj aktoroj",
    "Could not load this episode": "Ne eblis ŝargi ĉi tiun epizodon",
    # notifications
    "Mark all read": "Marki ĉion legita",
    "Mark as read": "Marki legita",
    "Read again": "Legi denove",
    "Delete all": "Forigi ĉion",
    "No notifications yet.\nNew episodes of shows you track will show up here.": (
        "Ankoraŭ neniu sciigo.\nNovaj epizodoj de serioj, kiujn vi sekvas, aperos ĉi tie."
    ),
    # social
    "Find people": "Trovi homojn",
    "Feed": "Novaĵoj",
    "Find": "Serĉi",
    "Following": "Sekvataj",
    "Social": "Socia",
    "Your feed is empty. Follow people in Find!": "Via fluo estas malplena. Sekvu homojn en Serĉi!",
    "Follow": "Sekvi",
    "Unfollow": "Ĉesi sekvi",
    "No users found": "Neniu uzanto trovita",
    "You are not following anyone yet": "Vi ankoraŭ sekvas neniun",
    "{eps}/{total} eps": "{eps}/{total} ep.",
    "{eps}/1 ep": "{eps}/1 ep.",
    "1 saved": "1 konservita",
    "{n} saved": "{n} konservitaj",
    "1 follower": "1 sekvanto",
    "{n} followers": "{n} sekvantoj",
    "1 following": "1 sekvata",
    "{n} following": "{n} sekvataj",
    "{eps} eps": "{eps} ep.",
    "TV Show · Episode grades": "Televidserio · Notoj de la epizodoj",
    "TV Show · Season": "Televidserio · Sezono",
    # user profile
    "{time} watched": "{time} spektita",
    "Nothing saved yet": "Ankoraŭ nenio konservita",
    # comments
    "Write a comment…": "Skribu komenton…",
    # episode grade grid
    "Share episode grades": "Kunhavigi la notojn de la epizodoj",
    "My grades": "Miaj notoj",
    "Renar average": "Mezumo de Renar",
    "TMDB average": "Mezumo de TMDB",
    "Could not load episode grades": "Ne eblis ŝargi la notojn de la epizodoj",
    "No episodes to show yet": "Ankoraŭ neniuj epizodoj por montri",
    # share card rating
    "My rating on share cards": "Mia takso sur kunhavigitaj bildoj",
    "Share images show your own rating instead of the community average.": (
        "La bildoj, kiujn vi kunhavigas, montras vian takson anstataŭ la komunuman mezumon."
    ),
    # library page size
    "Library page size": "Paĝogrando de la biblioteko",
    "Items loaded at a time while you scroll your library.": "Eroj ŝargataj samtempe dum vi rulumas vian bibliotekon.",
    "Choose how many items load at a time with Premium": "Elektu kiom da eroj ŝargiĝas samtempe per Premium",
    "Could not save this setting": "Ne eblis konservi ĉi tiun agordon",
    "Still saving the last change.": "La lasta ŝanĝo ankoraŭ konserviĝas.",
    # season rating
    "Rate season": "Taksi la sezonon",
    "Season rating: {n}": "Takso de la sezono: {n}",
    "Season finished. You can rate it now": "Sezono finita. Vi nun povas taksi ĝin",
    # diary
    "Diary": "Taglibro",
    "Everything you watched, day by day": "Ĉio, kion vi spektis, tagon post tago",
    "From": "De",
    "To": "Ĝis",
    "Clear dates": "Forigi datojn",
    "Nothing watched yet": "Ankoraŭ nenio spektita",
    "Nothing watched matches these filters": "Nenio spektita kongruas kun ĉi tiuj filtriloj",
    # comments (cont.)
    "Newest first": "Plej novaj unue",
    "Oldest first": "Plej malnovaj unue",
    # month abbreviations (media_labels.format_date)
    "Jan": "jan",
    "{day} {month} {year}": "{day} {month} {year}",
    "Feb": "feb",
    "Mar": "mar",
    "Apr": "apr",
    "May": "maj",
    "Jun": "jun",
    "Jul": "jul",
    "Aug": "aŭg",
    "Sep": "sep",
    "Oct": "okt",
    "Nov": "nov",
    "Dec": "dec",
    "Could not load comments": "Ne eblis ŝargi la komentojn",
    "Load more comments": "Ŝargi pliajn komentojn",
    "No comments yet. Be the first!": "Ankoraŭ neniu komento. Estu la unua!",
    "Reply": "Respondi",
    "Deleted comment": "Forigita komento",
    "Write a reply…": "Skribu respondon…",
    "1 reply": "1 respondo",
    "{n} replies": "{n} respondoj",
    "Hide replies": "Kaŝi respondojn",
    "Report": "Raporti",
    "Unreport": "Retiri raporton",
    "Comment reported": "Komento raportita",
    "Report removed": "Raporto retirita",
    # blocking, and reporting reviews and profiles
    "Review reported": "Recenzo raportita",
    "Profile reported": "Profilo raportita",
    "Block": "Bloki",
    "Block author": "Bloki aŭtoron",
    "Block {username}?": "Ĉu bloki {username}?",
    "You won't see each other's comments, reviews or profile, and you'll stop following each other.": (
        "Vi ne vidos la komentojn, recenzojn nek profilon unu de la alia, kaj vi ĉesos sekvi unu la alian."
    ),
    "{username} blocked": "{username} blokita",
    "{username} unblocked": "{username} malblokita",
    "Blocked users": "Blokitaj uzantoj",
    "Unblock": "Malbloki",
    "Badges": "Insignoj",
    "Badge": "Insigno",
    "No badges yet": "Ankoraŭ neniu insigno",
    "You earned a badge": "Vi gajnis insignon",
    "View badge": "Vidi la insignon",
    "Show all {n}": "Montri ĉiujn {n}",
    "Earned {date}": "Gajnita je {date}",
    "Silver": "Arĝento",
    "Gold": "Oro",
    "On air": "En elsendo",
    "Binge": "Maratono",
    "Premiere night": "Premiera nokto",
    "Finale": "Granda finalo",
    "Daily streak": "Ĉiutaga sinsekvo",
    "Daily streak: {days} · longest {longest}": "Ĉiutaga sinsekvo: {days} · plej longa {longest}",
    "{n} day": "{n} tago",
    "{n} days": "{n} tagoj",
    "{n} day in a row": "{n} tago sinsekva",
    "{n} days in a row": "{n} sinsekvaj tagoj",
    "An episode within a day of airing": "Epizodo en la tago de sia elsendo aŭ la sekva",
    "{n} episodes within a day of airing": "{n} epizodoj en la tago de sia elsendo aŭ la sekva",
    "An episode in 24 hours": "Epizodo en 24 horoj",
    "{n} episodes in 24 hours": "{n} epizodoj en 24 horoj",
    "A season premiere within a day of airing": "Sezona premiero en la tago de sia elsendo aŭ la sekva",
    "Season premieres of {n} shows within a day of airing": (
        "Sezonaj premieroj de {n} serioj en la tago de sia elsendo aŭ la sekva"
    ),
    "A series finale within a day of airing": "Fino de serio en la tago de sia elsendo aŭ la sekva",
    "{n} series finales within a day of airing": "Finoj de {n} serioj en la tago de sia elsendo aŭ la sekva",
    "You haven't blocked anyone": "Vi blokis neniun",
    "Like": "Ŝati",
    "Unlike": "Forigi ŝaton",
    # profile
    "Saved": "Konservitaj",
    "Watched": "Spektita",
    "Followers": "Sekvantoj",
    "Could not load profile": "Ne eblis ŝargi la profilon",
    "Account": "Konto",
    "Edit profile": "Redakti profilon",
    "Name, email and photo": "Nomo, retpoŝto kaj foto",
    "Change password": "Ŝanĝi pasvorton",
    "Activity feed": "Aktivaĵa fluo",
    "Appearance": "Aspekto",
    "Theme": "Etoso",
    "Language": "Lingvo",
    "Session": "Seanco",
    "Sign out": "Elsaluti",
    "About": "Pri",
    "Server version": "Versio de la servilo",
    # in-app update (Profile → App version)
    "{current} · {latest} available": "{current} · {latest} disponebla",
    "Update": "Ĝisdatigi",
    "Downloading… {percent}%": "Elŝutante… {percent}%",
    "Renar {version} is available": "Renar {version} estas disponebla",
    # desktop in-app updater (Settings › Updates, the banner)
    "Renar {version} is installed. It starts when you close Renar.": (
        "Renar {version} estas instalita. Ĝi startas kiam vi fermas Renar."
    ),
    "Ready to install": "Preta por instali",
    "Not checked yet": "Ankoraŭ ne kontrolita",
    "This copy was built from source. Update it with git pull and a new build.": (
        "Ĉi tiu kopio estis konstruita el fontkodo. Ĝisdatigu ĝin per git pull kaj nova konstruo."
    ),
    "Up to date. Checked at {time}.": "Ĝisdata. Kontrolita je {time}.",
    "Renar {version} has no build for this system yet.": (
        "Renar {version} ankoraŭ ne havas version por ĉi tiu sistemo."
    ),
    "Renar {version} isn't signed with Renar's release key, so it isn't offered.": (
        "Renar {version} ne estas subskribita per la eldona ŝlosilo de Renar, do ĝi ne estas proponata."
    ),
    "Renar {version} is skipped.": "Renar {version} estas preterpasita.",
    "The download stopped getting data, so it wasn't installed. Try again.": (
        "La elŝuto ĉesis ricevi datumojn, do ĝi ne estis instalita. Provu denove."
    ),
    "The download took longer than 30 minutes and was stopped. Try again.": (
        "La elŝuto daŭris pli ol 30 minutojn kaj estis haltigita. Provu denove."
    ),
    "This build can't check downloads, so the update wasn't installed.": (
        "Ĉi tiu versio ne kapablas kontroli elŝutojn, do la ĝisdatigo ne estis instalita."
    ),
    "No permission to update Renar, so it wasn't changed.": (
        "Mankas permeso por ĝisdatigi Renar, do ĝi ne estis ŝanĝita."
    ),
    "The update is already being installed.": "La ĝisdatigo jam estas instalata.",
    "No downloaded update is ready to install. Tap Update first.": (
        "Neniu elŝutita ĝisdatigo pretas por instali. Unue alklaku Ĝisdatigi."
    ),
    "Couldn't install the update, so Renar is unchanged. Get the new version from {url}.": (
        "Ne eblis instali la ĝisdatigon, do Renar restas sama. Akiru la novan version ĉe {url}."
    ),
    "Update and restart": "Ĝisdatigi kaj rekomenci",
    "Check for updates automatically": "Kontroli ĝisdatigojn aŭtomate",
    "Check now": "Kontroli nun",
    "Skip this version": "Preterpasi ĉi tiun version",
    "Stop skipping": "Ĉesi preterpasi",
    "Updates": "Ĝisdatigoj",
    "The download didn't match its checksum or size, so it wasn't installed. Try again.": (
        "La elŝuto ne kongruas kun la kontrolsumo nek kun la grandeco, do ĝi ne estis instalita. Provu denove."
    ),
    "The download isn't signed with Renar's release key, so it wasn't installed.": (
        "La elŝuto ne estas subskribita per la eldona ŝlosilo de Renar, do ĝi ne estis instalita."
    ),
    "Couldn't download the update. Check your connection and try again.": (
        "Ne eblis elŝuti la ĝisdatigon. Kontrolu la konekton kaj provu denove."
    ),
    "The download took longer than 30 minutes and was stopped. Tap Update to continue where it stopped.": (
        "La elŝuto daŭris pli ol 30 minutojn kaj ĉesis. Tuŝu Ĝisdatigi por daŭrigi de kie ĝi ĉesis."
    ),
    "The update is larger than 200 MB, so it wasn't downloaded.": (
        "La ĝisdatigo pesas pli ol 200 MB, do ĝi ne elŝutiĝis."
    ),
    "A newer version is larger than 200 MB, so Renar can't download it here.": (
        "Nova versio pesas pli ol 200 MB, do Renar ne povas elŝuti ĝin ĉi tie."
    ),
    "The update's download address isn't https, so it wasn't downloaded.": (
        "La elŝutadreso de la ĝisdatigo ne estas https, do ĝi ne elŝutiĝis."
    ),
    "A newer version's download address isn't https, so Renar won't download it.": (
        "La elŝutadreso de nova versio ne estas https, do Renar ne elŝutos ĝin."
    ),
    "Couldn't check for updates. Try again later.": ("Ne eblis serĉi ĝisdatigojn. Provu poste."),
    "A plain-http server address saved by an older version was removed: this app uses https servers only.": (
        "Forigita estis adreso de servilo en simpla http, konservita de malnova versio: la aplikaĵo uzas nur "
        "https-servilojn."
    ),
    "Allow Renar to install updates, then tap Update again.": (
        "Permesu al Renar instali ĝisdatigojn, poste tuŝu Ĝisdatigi denove."
    ),
    "Couldn't start the installer.": "Ne eblis malfermi la instalilon.",
    "Checked and ready. If Play Protect blocks it, tap More details, then Install anyway.": (
        "Kontrolita kaj preta. Se Play Protect blokas ĝin, tuŝu Pliaj detaloj, poste Instali tamen."
    ),
    "Unavailable": "Neatingebla",
    "Current password": "Nuna pasvorto",
    "New password (min 8 chars)": "Nova pasvorto (almenaŭ 8 signoj)",
    "Password changed": "Pasvorto ŝanĝita",
    "Gruvbox soft": "Gruvbox milda",
    "Default": "Defaŭlta",
    "Default theme": "Defaŭlta etoso",
    "Light theme": "Hela etoso",
    "Dark theme": "Malhela etoso",
    "Midnight violet": "Noktomeza violo",
    "Light": "Hela",
    "Gruvbox hard": "Gruvbox malmola",
    "Gruvbox light": "Gruvbox hela",
    "Nord": "Nord",
    "Dracula": "Dracula",
    "Solarized light": "Solarized hela",
    "Solarized dark": "Solarized malhela",
    "Catppuccin mocha": "Catppuccin mocha",
    "Monokai": "Monokai",
    "One Dark": "One Dark",
    "Everforest": "Everforest",
    "Everforest light": "Everforest hela",
    "Catppuccin latte": "Catppuccin latte",
    "Ayu dark": "Ayu malhela",
    "Ayu light": "Ayu hela",
    # edit profile
    "Applying…": "Aplikante…",
    "An image is still being applied.": "Bildo ankoraŭ estas aplikata.",
    "Photo updated ✓": "Foto ĝisdatigita ✓",
    "Upload failed": "Alŝuto malsukcesis",
    "No file selected": "Neniu dosiero elektita",
    "Could not read that file": "Ne eblis legi tiun dosieron",
    "Uploading…": "Alŝutante…",
    'Type "{username}" to confirm': 'Tajpu "{username}" por konfirmi',
    "Username does not match": "La uzantnomo ne kongruas",
    "Delete account?": "Ĉu forigi la konton?",
    (
        "Your account, library, episode history, comments and follows will be deleted "
        "after a waiting period. Until it ends, you can cancel from your profile."
    ): (
        "Viaj konto, biblioteko, epizoda historio, komentoj kaj sekvoj estos forigitaj post "
        "atendoperiodo. Ĝis ĝia fino vi povas nuligi tion en via profilo."
    ),
    "Delete forever": "Forigi por ĉiam",
    "Profile saved": "Profilo konservita",
    "Your email changes to {email} once you enter the codes we sent.": (
        "Via retpoŝto ŝanĝiĝas al {email}, kiam vi enigos la kodojn, kiujn ni sendis."
    ),
    "Enter the code": "Enigu la kodon",
    "This account has an authenticator: enter its code too.": (
        "Ĉi tiu konto havas aŭtentigilon: enigu ankaŭ ĝian kodon."
    ),
    "Cancel the change": "Nuligi la ŝanĝon",
    "Email change cancelled": "Ŝanĝo de retpoŝto nuligita",
    "Your email change to {email} isn't confirmed yet. Until then you keep using your current one.": (
        "La ŝanĝo de via retpoŝto al {email} ankoraŭ ne estas konfirmita. Ĝis tiam vi uzas la nunan."
    ),
    "Profile settings": "Profilaj agordoj",
    "Save changes": "Konservi ŝanĝojn",
    "Delete account…": "Forigi konton…",
    # import
    "Import": "Importi",
    "Overall progress": "Ĝenerala progreso",
    "Import failed: {error}": "Importo malsukcesis: {error}",
    "Import complete": "Importo kompletita",
    "{n} updated with new data": "{n} ĝisdatigitaj kun novaj datumoj",
    "1 updated with new data": "1 ĝisdatigita kun novaj datumoj",
    "{n} already in your library": "{n} jam en via biblioteko",
    "Go to library": "Iri al la biblioteko",
    "Matching shows": "Kongruigante seriojn",
    "Importing episode history": "Importante epizodan historion",
    "Matching movies": "Kongruigante filmojn",
    "Importing comments": "Importante komentojn",
    "Importing rewatches": "Importante rerigardojn",
    "Couldn't match ({n})": "Ne eblis kongrui ({n})",
    "These may not be in the catalog yet, or the title didn't match closely enough. Try re-running the import later.": (
        "Eblas, ke ili ankoraŭ ne estas en la katalogo, aŭ ke la titolo ne sufiĉe kongruis. "
        "Provu ree ruli la importon poste."
    ),
    # export
    "Export your data": "Eksportu viajn datumojn",
    "Download everything Renar stores about your account": "Elŝutu ĉion, kion Renar konservas pri via konto",
    "Request export": "Peti eksporton",
    "Download": "Elŝuti",
    "Queued…": "Envice…",
    "Preparing your export…": "Preparante vian eksporton…",
    "Your export is ready.": "Via eksporto pretas.",
    "Export failed: {error}": "Eksporto malsukcesis: {error}",
    "Requesting…": "Petante…",
    "Could not save the file": "Ne eblis konservi la dosieron",
    "Request a new export": "Peti novan eksporton",
    "Retry export": "Reprovi eksporton",
    "A full copy of everything Renar knows about your account, ready to download.": (
        "Kompleta kopio de ĉio, kion Renar scias pri via konto, preta por elŝuto."
    ),
    (
        "Available to every account. A fresh export can be requested every 7 days "
        "(1 day for premium). Premium never changes whether you can export, only how "
        "often and how quickly."
    ): (
        "Disponebla por ĉiu konto. Nova eksporto povas esti petita ĉiujn 7 tagojn (1 tagon kun Premium). Premium "
        "neniam ŝanĝas, ĉu vi povas eksporti, nur kiom ofte kaj rapide."
    ),
    # import (unified: backend auto-detects the origin)
    "Restore a Renar export, or migrate from TV Time": "Restarigu eksportaĵon de Renar, aŭ migru el TV Time",
    "Choose export file": "Elekti eksportan dosieron",
    "Restoring profile settings": "Restarigante profilajn agordojn",
    "Importing library": "Importante la bibliotekon",
    "Restoring follows": "Restarigante sekvatojn",
    "Library entries added": "Bibliotekaj eroj aldonitaj",
    "Episodes recorded": "Epizodoj registritaj",
    "Comments imported": "Komentoj importitaj",
    "Shows matched": "Serioj trovitaj",
    "Movies matched": "Filmoj trovitaj",
    "Rewatches recorded": "Rerigardoj registritaj",
    "Follows restored": "Sekvatoj restarigitaj",
    "Blocks restored": "Blokoj restarigitaj",
    "{n} entries already in your library": "{n} jam estis en via biblioteko",
    "1 entry already in your library": "1 ero jam estis en via biblioteko",
    "{n} follows already in place": "{n} sekvatoj jam estis aktivaj",
    "1 follow already in place": "1 sekvato jam estis aktiva",
    "{n} comments couldn't be reattached": "{n} komentoj ne povis esti rekunligitaj",
    "1 comment couldn't be reattached": "1 komento ne povis esti rekunligita",
    "Importing lists": "Importante la listojn",
    "Importing reviews": "Importante la recenzojn",
    "Restoring pictures": "Restarigante la bildojn",
    "Lists restored": "Listoj restarigitaj",
    "Reviews restored": "Recenzoj restarigitaj",
    "Pictures restored": "Bildoj restarigitaj",
    "{n} reviews couldn't be restored": "{n} recenzoj ne povis esti restarigitaj",
    "1 review couldn't be restored": "1 recenzo ne povis esti restarigita",
    "{n} pictures couldn't be restored": "{n} bildoj ne povis esti restarigitaj",
    "1 picture couldn't be restored": "1 bildo ne povis esti restarigita",
    "Source": "Fonto",
    "Choose a source above first": "Unue elektu fonton supre",
    "{n} failed due to a server error, try re-running the import": (
        "{n} malsukcesis pro servila eraro, provu reruli la importon"
    ),
    (
        "Pick where your export is from below, then upload the file. Renar checks "
        "it matches before importing anything, so a wrong guess never overwrites "
        "your library."
    ): (
        "Indiku sube la fonton de via eksportaĵo, poste alŝutu la dosieron. Renar kontrolas ĉu ĝi kongruas "
        "antaŭ importi ion, do malĝusta diveno neniam superskribus vian bibliotekon."
    ),
    # premium
    "Premium": "Premium",
    "Verified": "Kontrolita",
    "Reviewer": "Recenzanto",
    "First crew": "Unua ŝipanaro",
    "First crew: helped test Renar before its release": ("Unua ŝipanaro: helpis testi Renar antaŭ la eldono"),
    "Yours for life": "Via por ĉiam",
    "Active until {date}": "Aktiva ĝis {date}",
    "Not active": "Ne aktiva",
    "Ask the server admin to activate premium on your account.": (
        "Petu la serviladministranton aktivigi Premium por via konto."
    ),
    "Badge, colors and custom posters": "Insigno, koloroj kaj propraj afiŝoj",
    "Preview": "Antaŭrigardo",
    "Style": "Stilo",
    "Ring around your photo": "Ringo ĉirkaŭ via foto",
    "Username color": "Koloro de la uzantnomo",
    "Verification": "Kontrolo",
    "Your account is verified": "Via konto estas kontrolita",
    "Verification request pending": "Kontrolpeto atendas",
    "Withdraw request": "Retiri peton",
    "Request verification": "Peti kontrolon",
    "Verification is a Premium add-on for public figures: opt in and your badge upgrades from Premium to Verified.": (
        "Kontrolo estas Premium-aldonaĵo por publikaj personoj: aktivigu ĝin, kaj via insigno pliboniĝas de Premium "
        "al kontrolita."
    ),
    "Custom posters": "Propraj afiŝoj",
    "Changing posters is a premium feature.": "Ŝanĝi afiŝojn estas Premium-funkcio.",
    "About premium": "Pri Premium",
    "Change poster": "Ŝanĝi afiŝon",
    "Poster updated": "Afiŝo ĝisdatigita",
    "Official posters": "Oficialaj afiŝoj",
    "No alternate posters found": "Neniuj alternativaj afiŝoj troviĝis",
    "Could not load posters": "Ne eblis ŝargi la afiŝojn",
    "Upload image": "Alŝuti bildon",
    "Use default poster": "Uzi la defaŭltan afiŝon",
    "Custom backdrops": "Propraj fonbildoj",
    "Changing backdrops is a premium feature.": "Ŝanĝi fonbildojn estas Premium-funkcio.",
    "Change backdrop": "Ŝanĝi fonbildon",
    "Backdrop updated": "Fonbildo ĝisdatigita",
    "Official backdrops": "Oficialaj fonbildoj",
    "No alternate backdrops found": "Neniuj alternativaj fonbildoj troviĝis",
    "Could not load backdrops": "Ne eblis ŝargi la fonbildojn",
    "Use default backdrop": "Uzi la defaŭltan fonbildon",
    "Custom episode stills": "Propraj epizodaj bildoj",
    "Changing episode stills is a premium feature.": "Ŝanĝi epizodajn bildojn estas Premium-funkcio.",
    "Change episode still": "Ŝanĝi epizodan bildon",
    "Episode still updated": "Epizoda bildo ĝisdatigita",
    "Official stills": "Oficialaj bildoj",
    "No alternate stills found": "Neniuj alternativaj bildoj troviĝis",
    "Could not load stills": "Ne eblis ŝargi la bildojn",
    "Use default still": "Uzi la defaŭltan bildon",
    "Background image": "Fona bildo",
    "Upload an image to show behind your profile header.": "Alŝutu bildon por montri malantaŭ via profila kaplinio.",
    "Upload background image": "Alŝuti fonan bildon",
    "Remove background": "Forigi fonon",
    # upcoming countdowns (past)
    "1 DAY AGO": "ANTAŬ 1 TAGO",
    "{n} DAYS AGO": "ANTAŬ {n} TAGOJ",
    "{n} WK AGO": "ANTAŬ {n} SEM.",
    "{n} WKS AGO": "ANTAŬ {n} SEM.",
    "{n} MO AGO": "ANTAŬ {n} MON.",
    "{n} MOS AGO": "ANTAŬ {n} MON.",
    "{n} YR AGO": "ANTAŬ {n} JARO",
    "{n} YRS AGO": "ANTAŬ {n} JAROJ",
    "Today": "Hodiaŭ",
    "Coming up": "Poste",
    "Back to today": "Reen al hodiaŭ",
    # ranking, ratings, genres, premium, avatar/background pickers
    "#{rank}": "#{rank}",
    "Avg {avg} · {count} rated": "Meznombro {avg} · {count} taksitaj",
    "By day of week": "Laŭ tago de semajno",
    "Could not load ranking": "Ne eblis ŝargi la rangon",
    "Custom photo ring & username color": "Propra fotorondo kaj nomkoloro",
    "Custom posters, backdrops & episode stills": "Propraj afiŝoj, fonbildoj kaj epizodaj bildoj",
    "Custom profile background image": "Propra profila fona bildo",
    "Custom watch-status colors": "Propraj koloroj de spektstato",
    "Dislike": "Malŝati",
    "Drag to choose what part is visible": "Trenu por elekti la videblan parton",
    "Extra app themes": "Pliaj etosoj de la aplikaĵo",
    "Genres": "Ĝenroj",
    "Leaderboard rankings": "Rangotabeloj",
    "More episode label formats": "Pliaj formatoj de epizodetikedo",
    "No genres yet": "Ankoraŭ neniuj ĝenroj",
    "No ratings yet": "Ankoraŭ neniuj taksoj",
    "No shows watched yet": "Ankoraŭ neniu spektita serio",
    "Position your photo": "Poziciigu vian foton",
    "Premium badge next to your name": "Premium-insigno apud via nomo",
    "Premium unlocks your rank by total watch time": "Premium malŝlosas vian rangon laŭ totala spektita tempo",
    "Priority access to free features": "Prioritata aliro al senpagaj funkcioj",
    "Ranking": "Rango",
    "Rankings are a premium feature": "Rangoj estas Premium-funkcio",
    "Rating distribution": "Distribuo de taksoj",
    "Ratings": "Taksoj",
    "Remove dislike": "Forigi malŝaton",
    "Requires Premium": "Postulas Premium",
    "Tap to see what premium unlocks": "Tuŝu por vidi, kion Premium malŝlosas",
    "Total rated": "Totalaj taksitaj",
    "Unlock more themes with Premium": "Malŝlosu pliajn etosojn per Premium",
    "Verified badge for public figures": "Kontrolita insigno por publikaj figuroj",
    "What premium includes": "Kion Premium inkluzivas",
    "Your profile photo sits in the circle. Drag to choose what shows behind it": (
        "Via profila foto estas en la cirklo. Trenu por elekti, kio montriĝas malantaŭe"
    ),
    "of {total}": "el {total}",
    "of {total} · {standing}": "el {total} · {standing}",
    "#{rank} of {total}": "#{rank} el {total}",
    "#{rank} of {total} · {standing}": "#{rank} el {total} · {standing}",
    "top {pct}%": "supraj {pct}%",
    "bottom {pct}%": "lastaj {pct}%",
    "Premium unlocks your ranking": "Premium malŝlosas vian rangon",
    "{week} eps · 7d · {streak}d streak": "{week} ep. · 7t · sinsekvo de {streak}t",
    # home
    "Home": "Hejmo",
    "Continue-watching hero": "Daŭrigo-karto",
    "Show a large featured card for your most recent watch at the top of Home.": (
        "Montru grandan elstaran karton por via plej lastatempa spektado supre de Hejmo."
    ),
    "Show original titles": "Montri originalajn titolojn",
    "Always show each title in its original language instead of yours.": (
        "Ĉiam montru ĉiun titolon en ĝia originala lingvo anstataŭ la via."
    ),
    "Open on Home": "Malfermi ĉe Hejmo",
    "Launch into Home instead of Library.": "Lanĉi ĉe Hejmo anstataŭ Biblioteko.",
    "CONTINUE": "DAŬRIGI",
    "Mark next episode watched": "Marki la sekvan epizodon spektita",
    "Mark as watched": "Marki kiel spektita",
    "ALSO IN PROGRESS": "ANKAŬ EN PROGRESO",
    "Nothing in progress": "Nenio en progreso",
    "Pick something up on your library to see it here.": "Elektu ion en via biblioteko por vidi ĝin ĉi tie.",
    "See full library →": "Vidi plenan bibliotekon →",
    # home progress style
    "Home progress style": "Stilo de progreso de Hejmo",
    "Colors & styles": "Koloroj kaj stiloj",
    "Unlock custom colors with Premium": "Malŝlosu proprajn kolorojn per Premium",
    "Choose how season and series progress show up on Home.": (
        "Elektu, kiel montriĝas la progreso de sezono kaj serio en Hejmo."
    ),
    "Colors": "Koloroj",
    "Season progress color": "Koloro de progreso de sezono",
    "Series progress color": "Koloro de progreso de serio",
    "Custom colors are a Premium feature.": "Propraj koloroj estas Premium-funkcio.",
    "Unlock with Premium": "Malŝlosi per Premium",
    "More Home progress styles & colors": "Pliaj stiloj kaj koloroj de progreso en Hejmo",
    "Unlock more styles with Premium": "Malŝlosu pliajn stilojn per Premium",
    "Set as default": "Agordi kiel defaŭlta",
    "Apply this hex color": "Apliki ĉi tiun deksesuman koloron",
    # episode label style
    "Episode label": "Epizodetikedo",
    "Choose how season and episode numbers show up next to episode titles.": (
        "Elektu kiel la numeroj de sezono kaj epizodo aperas apud la titoloj de epizodoj."
    ),
    # library updates
    "Remove": "Forigi",
    'Remove "{title}"?': 'Ĉu forigi "{title}"?',
    "This will also erase its logged progress and rating. It can't be undone.": (
        "Ĉi tio ankaŭ forigos la registritajn progreson kaj takson. Ne eblas malfari tion."
    ),
    "Mark as {status}": "Marki kiel {status}",
    # library status colors
    "Status colors": "Stataj koloroj",
    "Choose an accent color for each status. It shows up as the badge bar on Library cards.": (
        "Elektu akcentan koloron por ĉiu stato. Ĝi aperas kiel la insigniostrio sur Bibliotekkartoj."
    ),
    "Custom status colors are a Premium feature.": "Propraj stataj koloroj estas Premium-funkcio.",
    # appearance colors (pill colors tab)
    "Pill colors": "Koloroj de la kapsuleto",
    "Countdown pill": "Retrokalkula kapsuleto",
    "Choose a color for each countdown tier on Upcoming: today/tomorrow, this week, later, and past.": (
        "Elektu koloron por ĉiu retrokalkula nivelo en Venontaj: hodiaŭ/morgaŭ, ĉi tiu semajno, poste kaj pasinteco."
    ),
    "Today / tomorrow": "Hodiaŭ / morgaŭ",
    "This week": "Ĉi tiu semajno",
    "Later": "Poste",
    "Weeks out": "Pli malproksimaj semajnoj",
    "Past": "Pasinteco",
    "A few days ago": "Antaŭ kelkaj tagoj",
    # comments
    "Post": "Sendi",
    # welcome / onboarding
    "Welcome to Renar": "Bonvenon al Renar",
    "Your films, shows & books in one place. Here's a quick look at what's where.": (
        "Viaj filmoj, serioj kaj libroj en unu loko. Jen rapida superrigardo de kio estas kie."
    ),
    (
        "Your continue-watching hub: pick up where you left off. The logo in the top-left corner (shown the same way "
        "on every other tab) always brings you back here."
    ): (
        "Via centro por daŭrigi rigardadon: reprenu, kie vi ĉesis. La emblemo en la supra maldekstra angulo (sama "
        "sur ĉiuj langetoj) ĉiam revenigas vin ĉi tien."
    ),
    "Everything you're watching, watched, or plan to watch. Add titles and track progress season by season.": (
        "Ĉio, kion vi rigardas, rigardis aŭ planas rigardi. Aldonu titolojn kaj spuradu progreson sezono post sezono."
    ),
    "Discover new films and shows, browse by genre, and see what's trending.": (
        "Malkovru novajn filmojn kaj seriojn, foliumu laŭ ĝenro kaj vidu, kio furoras."
    ),
    "New episodes and releases for the titles you follow, so you never miss a premiere.": (
        "Novaj epizodoj kaj eldonoj de titoloj, kiujn vi sekvas, por neniam maltrafi premieron."
    ),
    "Your watch time, ratings, and genre breakdown: a look back at everything you've watched.": (
        "Via spektotempo, taksoj kaj distribuo laŭ ĝenro: retrospekto pri ĉio, kion vi spektis."
    ),
    "Profile & friends": "Profilo kaj amikoj",
    "Customize your profile, follow friends, and see their activity from the Profile tab.": (
        "Personeciigu vian profilon, sekvu amikojn kaj vidu ilian agadon el la langeto Profilo."
    ),
    "Get Started": "Ekkomenci",
    "Next": "Sekva",
    "Previous": "Antaŭa",
    "Skip": "Preterpasi",
    "Tap the highlighted logo above to continue": "Tuŝetu la elstarigitan emblemon supre por daŭrigi",
    "Tap the highlighted tab below to continue": "Tuŝetu la elstarigitan langeton malsupre por daŭrigi",
    # episode
    "No more episodes": "Ne plu da epizodoj",
    # about
    "About Renar": "Pri Renar",
    "The name, the mark and the palette": "La nomo, la emblemo kaj la paletro",
    "The journey, and the vessel that holds it.": "La vojaĝo, kaj la vazo kiu tenas ĝin.",
    "The name": "La nomo",
    'Where "Renar" comes from, and how it\'s said.': 'De kie venas "Renar", kaj kiel oni ĝin prononcas.',
    "The mark & the palette": "La emblemo kaj la paletro",
    "Legal": "Jura",
    "Data sources, privacy policy and terms": "Datumfontoj, privateca politiko kaj kondiĉoj",
    "Content data": "Enhavaj datumoj",
    "Where Renar's film, TV and book data comes from.": (
        "De kie venas la datumoj pri filmoj, serioj kaj libroj de Renar."
    ),
    "Renar uses The Movie Database (TMDB) to fetch posters, titles, and episode data.": (
        "Renar uzas The Movie Database (TMDB) por akiri afiŝojn, titolojn kaj epizodajn datumojn."
    ),
    "TheTVDB is used as a fallback when TMDB has no match for a title.": (
        "TheTVDB estas uzata kiel alternativo kiam TMDB ne trovas kongruon por titolo."
    ),
    "Policies": "Politikoj",
    "Where to find our legal documents.": "Kie trovi niajn jurajn dokumentojn.",
    "Privacy Policy": "Privateca Politiko",
    "Terms of Service": "Servaj Kondiĉoj",
    "I'm 14 or older and I accept the {terms} and the {privacy}": (
        "Mi estas almenaŭ 14-jara kaj akceptas la {terms} kaj la {privacy}"
    ),
    "Tick the box to accept the Terms and confirm your age": (
        "Marku la skatolon por akcepti la Kondiĉojn kaj konfirmi vian aĝon"
    ),
    "Etymology": "Etimologio",
    "The spiral's meaning, and the colors it's drawn in.": (
        "La signifo de la spiralo, kaj la koloroj en kiuj ĝi estas desegnita."
    ),
    ('"Renar" is built from ren (journey, the course of a life) and -ar (vessel, the thing that holds and endures).'): (
        '"Renar" konsistas el ren (vojaĝo, la kurso de vivo) kaj -ar (vazo, tio, kio tenas kaj daŭras).'
    ),
    "ren: journey": "ren: vojaĝo",
    (
        "From a root for flowing and running its course, the same one behind old Celtic river names such as "
        "the Rhine (Gaulish Rēnos): a life, like a current, moves on and doesn't repeat itself."
    ): (
        "El radiko por flui kaj sekvi sian kurson, la sama kiel en malnovaj keltaj riveraj nomoj, ekzemple "
        "Rejno (gaŭle Rēnos): vivo, kiel fluo, antaŭeniras kaj ne ripetiĝas."
    ),
    "-ar: vessel": "-ar: vazo",
    (
        'A Latin suffix still alive in Galician, the one in pomar (orchard, "place of apples") and fogar '
        '(hearth, "place of fire"): a small ending that turns a thing into the place where it gathers and '
        "stays."
    ): (
        'Latina sufikso ankoraŭ vivanta en la galega, tiu en pomar ("loko de pomoj") kaj fogar ("loko de '
        'fajro"): malgranda finaĵo kiu igas ion la lokon kie ĝi kolektiĝas kaj restas.'
    ),
    "Pronunciation": "Prononco",
    "REN-ar, /ˈre.nar/, with a rolled r, as in Galician.": "REN-ar, /ˈre.nar/, kun rulita r, kiel en la galega.",
    (
        "It names two things at once: the journey itself, the continuous thread of a life, with every book, film, "
        "city and encounter along it; and the vessel that keeps it, the record without which the journey would leave "
        "no trace."
    ): (
        "Ĝi nomas du aferojn samtempe: la vojaĝon mem, la senĉesan fadenon de vivo, kun ĉiu libro, filmo, urbo kaj "
        "renkonto laŭlonge de ĝi; kaj la vazon, kiu tenas ĝin, la registron, sen kiu la vojaĝo lasus neniun spuron."
    ),
    (
        "Renar isn't an attested historical word. It's built to sound like one, inspired by the phonology of ancient "
        "Gallaecian and Proto-Celtic, the same way many enduring names are: a coherent invented history, not a claim "
        "to authenticity."
    ): (
        "Renar ne estas atestita historia vorto. Ĝi estas konstruita por soni kiel unu, inspirita de la fonologio de "
        "la antikva galekia kaj la prakelta, samkiel multaj daŭraj nomoj: kohera elpensita historio, ne aserto pri "
        "aŭtenteco."
    ),
    "The mark": "La emblemo",
    (
        "Every life shares the same few things: a point where it starts, a line, and two rings around them. "
        "Everything else is personal: where the point sits, how big the circle is, how far apart the rings "
        "are, how thick the line runs and which way it goes. This mark is one life drawn that way."
    ): (
        "Ĉiu vivo havas la samajn kelkajn aferojn: punkton kie ĝi komenciĝas, linion, kaj du ringojn "
        "ĉirkaŭe. Ĉio alia estas persona: kie la punkto sidas, kiom granda la cirklo estas, kiom "
        "malproksimaj la ringoj estas, kiom dika la linio estas kaj kien ĝi iras. Ĉi tiu emblemo estas unu "
        "vivo desegnita tiel."
    ),
    "The point: the start": "La punkto: la komenco",
    (
        "You, at birth. It's also the vessel: it goes with you and carries your record, whether that's an "
        "app, a diary or only memory. It can sit at the centre or nearer one edge, so some roads ahead are "
        "longer than others."
    ): (
        "Vi, ĉe naskiĝo. Ĝi estas ankaŭ la vazo: ĝi iras kun vi kaj portas vian registron, ĉu aplikaĵo, ĉu taglibro, "
        "ĉu nur memoro. Ĝi povas sidi en la centro aŭ pli proksime al unu rando, do iuj vojoj antaŭe estas pli "
        "longaj ol aliaj."
    ),
    "The line: ren": "La linio: ren",
    (
        "Your life. It thins as it goes, like a crayon wearing down, because time is being spent; how thick "
        "it starts and how fast it thins differ for everyone. Some lines run straight from start to end; "
        "others loop and spiral, living more in the same time. The finished line is the renar: the log of a "
        "life."
    ): (
        "Via vivo. Ĝi maldikiĝas dum ĝi iras, kiel kreteto kiu eluziĝas, ĉar tempo estas elspezata; kiom "
        "dika ĝi komenciĝas kaj kiom rapide ĝi maldikiĝas diferencas por ĉiu. Iuj linioj iras rekte de la "
        "komenco al la fino; aliaj bukliĝas kaj spiraliĝas, vivante pli en la sama tempo. La finita linio "
        "estas la renar: la registro de vivo."
    ),
    "The rings: the end": "La ringoj: la fino",
    (
        "Reaching the inner ring is when the end is marked. The gap after it is extra time, like stoppage "
        "time in a match: some lives end right at the first ring, others get a few more minutes, but every "
        "line ends before the second. Past it lies the otherworld."
    ): (
        "Atingi la internan ringon estas kiam la fino estas markita. La interspaco post ĝi estas kroma "
        "tempo, kiel aldonita tempo en matĉo: iuj vivoj finiĝas ĝuste ĉe la unua ringo, aliaj ricevas "
        "kelkajn minutojn pli, sed ĉiu linio finiĝas antaŭ la dua. Trans ĝi kuŝas la Alia Mondo."
    ),
    (
        "The spiral and its ring take their shape from the cup-and-ring carvings "
        "left across Atlantic Galicia in the Bronze Age, and from the old "
        "tradition of giving a seal or coin die a fixed boundary to live inside."
    ): (
        "La spiralo kaj ĝia ringo prenas sian formon de la tas-kaj-ringaj "
        "gravuraĵoj lasitaj tra Atlantika Galegio dum la Bronza Epoko, kaj de la "
        "malnova tradicio doni al sigelo aŭ monera stampilo fiksan limon por "
        "vivi interne."
    ),
    (
        "The rings are the threshold of the otherworld of Celtic and Galician lore, which the dead reach by "
        "a crossing, much as Charon ferried them in Greek myth. Galicia still says that whoever doesn't go "
        "to San Andrés de Teixido alive goes there dead."
    ): (
        "La ringoj estas la sojlo de la Alia Mondo de kelta kaj galega tradicio, kien la mortintoj alvenas "
        "per transiro, kiel per la boato de Karono en greka mito. En Galegio oni ankoraŭ diras, ke al San "
        "Andrés de Teixido iras morta tiu, kiu ne iris viva."
    ),
    "The palette": "La paletro",
    (
        "Granite and weathered bronze rather than terracotta and cream: colors worn by permanence, not warmed by "
        "nostalgia."
    ): (
        "Granito kaj eluzita bronzo anstataŭ terakoto kaj kremo: koloroj eluzitaj de daŭreco, ne varmigitaj de "
        "nostalgio."
    ),
    "Slate ink": "Ardeza inko",
    "The mark and the type.": "La emblemo kaj la tipara skribo.",
    "Patina": "Patino",
    "The single accent color, used once per view.": "La sola akcenta koloro, uzata unufoje po ekrano.",
    "Bronze": "Bronzo",
    "Reserved for the point where the line starts.": "Rezervita por la punkto kie la linio komenciĝas.",
    "Stone": "Ŝtono",
    "The ground the mark rests on.": "La fono sur kiu la emblemo ripozas.",
    "On dark": "Sur malhela fono",
    "On light": "Sur hela fono",
    "Loading more…": "Ŝargante pli…",
    "End of the list": "Fino de la listo",
    # custom themes
    "Custom themes": "Propraj etosoj",
    "Build your own theme with Premium": "Kreu vian propran etoson per Premium",
    "New custom theme": "Nova propra etoso",
    "New theme": "Nova etoso",
    "No custom themes yet.": "Ankoraŭ neniuj propraj etosoj.",
    "Building new custom themes is a Premium feature. Existing ones still apply.": (
        "Krei novajn proprajn etosojn estas Premium-funkcio. La jamaj daŭre aplikeblas."
    ),
    "Apply": "Apliki",
    'Using "{label}"': 'Uzante "{label}"',
    "Switch back": "Reveni al la antaŭa",
    "Share": "Kunhavigi",
    "Share season": "Kunhavigi sezonon",
    'Share "{label}"': 'Kunhavigi "{label}"',
    "Anyone can import this code to get an identical theme.": (
        "Iu ajn povas importi ĉi tiun kodon por ricevi identan etoson."
    ),
    "Copy code": "Kopii kodon",
    "Copied to clipboard": "Kopiite al tondujo",
    "Download .json": "Elŝuti .json",
    "Delete this theme?": "Ĉu forigi ĉi tiun etoson?",
    "Could not delete this theme": "Ne eblis forigi ĉi tiun etoson",
    "Could not import this theme": "Ne eblis importi ĉi tiun etoson",
    "Could not save this theme": "Ne eblis konservi ĉi tiun etoson",
    "Could not switch back": "Ne eblis reveni al la antaŭa etoso",
    "Import a theme": "Importi etoson",
    "Paste a theme code": "Algluu etoskodon",
    "Import code": "Importi kodon",
    "Pick .json file": "Elekti .json-dosieron",
    "or": "aŭ",
    "Paste from clipboard": "Alglui de tondujo",
    "Paste a code someone shared with you, or pick an exported .json file.": (
        "Algluu kodon, kiun iu kunhavigis kun vi, aŭ elektu eksportitan .json-dosieron."
    ),
    "Ready to import": "Preta por importo",
    "Untitled theme": "Sennoma etoso",
    "That doesn't look like a valid theme code": "Tio ne ŝajnas esti valida etoskodo",
    "That doesn't look like a valid theme file": "Tio ne ŝajnas esti valida etosdosiero",
    "Theme imported": "Etoso importita",
    "Theme saved": "Etoso konservita",
    "Could not apply this theme": "Ne eblis apliki ĉi tiun etoson",
    "Saved, but could not refresh the live theme": "Konservita, sed ne eblis aktualigi la aktivan etoson",
    "Name": "Nomo",
    "Dark": "Malluma",
    "Fix the seed color first": "Unue korektu la bazan koloron",
    "Left unset, an accent falls back to the default theme's.": (
        "Se ne agordita, emfazkoloro uzas tiun de la defaŭlta etoso."
    ),
    "Primary": "Ĉefa",
    "Secondary": "Duaranga",
    "Tertiary": "Triaranga",
    "Error": "Eraro",
    "Theme colors (optional)": "Etosaj koloroj (nedeviga)",
    "Left unset, these come from the base color automatically.": (
        "Se ne agorditaj, ili aŭtomate derivas de la baza koloro."
    ),
    "Sample text on this theme.": "Ekzempla teksto en ĉi tiu etoso.",
    "Save theme": "Konservi etoson",
    "Required": "Deviga",
    "Building custom themes is a Premium feature.": "Krei proprajn etosojn estas Premium-funkcio.",
    "Or enter a custom hex color": "Aŭ enigu propran deksesuman koloron",
    "Edit theme": "Redakti etoson",
    "Base color": "Baza koloro",
    "Sets the whole look: every other color in the app is derived from this one.": (
        "Difinas la tutan aspekton: ĉiuj aliaj koloroj de la aplikaĵo derivas de ĉi tiu."
    ),
    "More colors": "Pli da koloroj",
    "Quick picks": "Rapidaj elektoj",
    "Fine-tune colors (optional)": "Alĝustigi kolorojn (nedeviga)",
    "Medals & stats": "Medaloj kaj statistikoj",
    "Stats highlight": "Statistika emfazo",
    "Library status colors": "Stataj koloroj de la Biblioteko",
    "Clear": "Malplenigi",
    "Must be 6 hex digits": "Devas esti 6 deksesumaj ciferoj",
    # share
    "Could not create share image": "Ne eblis krei la kunhavigan bildon",
    "Copied share image to clipboard": "Kunhaviga bildo kopiita",
    "Sharing images isn't supported on this device": "Kunhavigi bildojn ne funkcias sur ĉi tiu aparato",
    "Film": "Filmo",
    "TV Show": "Televidserio",
    # per-rewatch rating history dialog
    "Rating history": "Taksohistorio",
    "Unrated": "Netaksita",
    "Could not load rating history": "Ne eblis ŝargi la taksohistorion",
    "Could not save rating. Please try again.": "Ne eblis konservi la takson. Bonvolu provi denove.",
    "Something went wrong": "Io misfunkciis",
    "The server is busy, please try again": "La servilo estas okupata, bonvolu reprovi",
    "Your session has ended. Please try again.": "Via seanco finiĝis. Bonvolu provi denove.",
    "{version} · build {build} · {channel}": "{version} · konstruo {build} · {channel}",
    "The server returned an error (HTTP {status}). Please try again.": (
        "La servilo redonis eraron (HTTP {status}). Bonvolu provi denove."
    ),
    "Connection lost, retrying…": "Konekto perdiĝis, reprovante…",
    "Could not load seasons {seasons} to check earlier episodes. Try again.": (
        "Ne eblis ŝargi la sezonojn {seasons} por kontroli la antaŭajn epizodojn. Bonvolu provi denove."
    ),
    "This item couldn't be shown": "Ĉi tiu ero ne eblis montri",
    "Couldn't load more. Tap to retry": "Ne eblis ŝargi pli. Tuŝu por reprovi",
    # Profile → About: build, licenses and links
    "Made by Breren": "Farita de Breren",
    "Third-party licenses": "Licencoj de triaj pakoj",
    "Report a problem": "Raporti problemon",
    "Every package in the app, with its license": "Ĉiu pakaĵo de la aplikaĵo kun ĝia licenco",
    "License": "Licenco",
    "App code (Python)": "Kodo de la aplikaĵo (Python)",
    "Engine and plugins (Flutter/Dart)": "Motoro kaj kromaĵoj (Flutter/Dart)",
    "Could not load the license text.": "Ne eblis ŝargi la tekston de la licenco.",
    "Unknown": "Nekonata",
    "Sideloaded APK": "Permane instalita APK",
    "Google Play": "Google Play",
    "Web": "Retejo",
    "Built from source": "Konstruita el la fontkodo",
    # when something was watched (item 52)
    "Watched {moment}": "Spektita je {moment}",
    "Add the date you watched it": "Aldonu la daton, kiam vi spektis ĝin",
    "Change the date": "Ŝanĝi la daton",
    "That moment hasn't come yet": "Tiu momento ankoraŭ ne venis",
    "Could not change the date. Please try again.": "Ne eblis ŝanĝi la daton. Bonvolu provi denove.",
    # where something was watched (item 53)
    "Where?": "Kie?",
    "Cinema": "Kinejo",
    "TV": "Televido",
    "Disc": "Disko",
    "File": "Dosiero",
    "Other": "Alia",
    "Streaming": "Retfluo",
    "Where you watched it": "Kie vi spektis ĝin",
    "Screen": "Ekrano",
    "Platform": "Platformo",
    "Computer": "Komputilo",
    "Tablet": "Tabuleto",
    "Phone": "Telefono",
    "Pirated": "Pirata",
    "TV channel": "Televida kanalo",
    "Search platforms": "Serĉi platformojn",
    "1 vote": "1 voĉdono",
    "{count} votes": "{count} voĉdonoj",
    "Could not load the services": "Ne eblis ŝargi la servojn",
    "Could not save where you watched it. Please try again.": (
        "Ne eblis konservi, kie vi spektis ĝin. Bonvolu provi denove."
    ),
    # error details the server sends (i18n/server_details.py)
    "That file is too large to import.": "La dosiero estas tro granda por importi.",
    "Another import is still running. Try again when it has finished.": (
        "Alia importo ankoraŭ daŭras. Provu denove kiam ĝi finiĝos."
    ),
    "There is no rewatch to undo.": "Ne estas rerigardo por malfari.",
    "Films and books have no seasons or episodes.": "Filmoj kaj libroj ne havas sezonojn nek epizodojn.",
    "This title is already in your library. Refresh and try again.": (
        "Ĉi tiu titolo jam estas en via biblioteko. Ĝisdatigu kaj provu denove."
    ),
    "This file is damaged and can't be read.": "Ĉi tiu dosiero estas difektita kaj ne legeblas.",
    "This file is damaged: it holds the same file twice.": (
        "Ĉi tiu dosiero estas difektita: ĝi enhavas la saman dosieron dufoje."
    ),
    (
        "You already have {title} in your library under that catalog match. Remove one of the two "
        "duplicate entries instead."
    ): ("Vi jam havas {title} en via biblioteko sub tiu katalogkongruo. Forigu unu el la du duoblaj eroj."),
    "That was deleted meanwhile.": "Tio estis forigita entretempe.",
    "Temporary server error, please retry": ("Provizora servila eraro. Bonvolu provi denove."),
    "A value in the request is out of range or otherwise unstorable for its field": (
        "Valoro en la peto estas ekster la intervalo aŭ ne povas esti konservita en sia kampo."
    ),
    "`from` must not be after `to`": "`from` ne povas esti post `to`",
    "A show needs a season and an episode": "Serio bezonas sezonon kaj epizodon",
    "Admin panel not configured: grant an account a role with `uv run admin-grant <username> admin`": (
        "La administra panelo ne estas agordita: donu rolon al konto per `uv run admin-grant <username> admin`"
    ),
    "Already verified": "Jam kontrolita",
    "An export is already in progress": "Eksporto jam okazas",
    "Could not read that image file": "Ne eblis legi tiun bildodosieron",
    "Current password is incorrect": "La nuna pasvorto ne estas ĝusta",
    "Email already confirmed": "La retpoŝto jam estas konfirmita",
    "Your email is already confirmed. Change it from your profile": (
        "La retpoŝto jam estas konfirmita. Ŝanĝu ĝin en via profilo"
    ),
    "Email already taken": "Tiu retpoŝto jam estas uzata",
    "Entry is already linked to a catalog title": "La ero jam estas ligita al katalogtitolo",
    "That file is too large (over {mb} MB)": "La dosiero estas tro granda (pli ol {mb} MB)",
    "Incorrect username or password": "Malĝusta uzantnomo aŭ pasvorto",
    "Invalid admin API token": "Nevalida ĵetono de la administra API",
    "Invalid or expired token": "Nevalida aŭ eksvalidiĝinta ĵetono",
    "item_ids must contain every item in this list exactly once": (
        "item_ids devas enhavi ĉiun eron de ĉi tiu listo ekzakte unufoje"
    ),
    "Mark this episode watched before rewatching it": "Marku ĉi tiun epizodon spektita antaŭ ol rerigardi ĝin",
    "Mark this title as finished before rewatching it": "Marku ĉi tiun titolon finita antaŭ ol rerigardi ĝin",
    "No export ready for this account": "Neniu eksporto pretas por ĉi tiu konto",
    "No ranking metrics configured": "Neniuj rangigaj mezuroj estas agorditaj",
    "Not authenticated": "Vi ne estas ensalutinta",
    "Not found": "Ne trovita",
    "Not on the reviewer whitelist": "Vi ne estas en la listo de recenzantoj",
    "Only a TV show has episodes": "Nur serioj havas epizodojn",
    "Only a TV show has seasons": "Nur serioj havas sezonojn",
    "Parent comment is not in this thread": "La respondata komento ne estas en ĉi tiu fadeno",
    "Parent comment not found": "La respondata komento ne troviĝis",
    "Premium required for background image": "Vi bezonas Premium por fona bildo",
    "Premium subscription required": "Vi bezonas abonon Premium",
    "Profile style is currently disabled": "La profilstilo estas nun malŝaltita",
    "Ranking is currently disabled": "La rangigo estas nun malŝaltita",
    "This premium feature is currently disabled": "Ĉi tiu Premium-funkcio estas nun malŝaltita",
    "Reply nesting limit reached": "Vi atingis la limon de ingitaj respondoj",
    "Request body too large": "La peto estas tro granda",
    "Rewatch event not found": "La rerigardo ne troviĝis",
    "season and episode must be given together": "Sezono kaj epizodo devas esti donitaj kune",
    "Session expired": "La seanco eksvalidiĝis",
    "Session expired. Reload the register page": "La seanco eksvalidiĝis. Reŝargu la paĝon de registriĝo",
    "Streaming services are unavailable right now": "La elsendfluaj servoj nun ne disponeblas",
    "That image is too large": "Tiu bildo estas tro granda",
    "That title was just linked by another request. Refresh and try again": (
        "Alia peto ĵus ligis tiun titolon. Reŝargu kaj reprovu"
    ),
    "This account has been banned": "Ĉi tiu konto estas forbarita",
    "This account is suspended": "Ĉi tiu konto estas suspendita",
    "Title already in this list": "La titolo jam estas en ĉi tiu listo",
    "Too many failed sign-in attempts. Please try again later.": (
        "Tro multaj malsukcesaj ensalutoj. Bonvolu reprovi poste."
    ),
    "Too many imports running right now. Please try again shortly.": (
        "Tro multaj importoj okazas nun. Bonvolu reprovi baldaŭ."
    ),
    "The import could not be started. Please try again shortly.": (
        "La importo ne povis komenciĝi. Bonvolu reprovi baldaŭ."
    ),
    "Too many new images": "Tro multaj novaj bildoj",
    "No book with that ISBN": "Neniu libro havas tiun ISBN",
    "That edition belongs to another book": "Tiu eldono apartenas al alia libro",
    "Not a valid ISBN": "Ne estas valida ISBN",
    "Too many open event streams": "Tro multaj malfermitaj eventfluoj",
    "Too many resend requests. Please wait before trying again.": (
        "Tro multaj resendaj petoj. Bonvolu atendi antaŭ ol reprovi."
    ),
    "Turnstile is not configured": "Turnstile ne estas agordita",
    "Unknown confirmation purpose": "Nekonata celo de konfirmo",
    "Unrecognized export file": "Nerekonata eksportdosiero",
    "User not found": "Uzanto ne troviĝis",
    "Username already taken": "Tiu uzantnomo jam estas uzata",
    "Checking…": "Kontrolante…",
    "Available": "Disponebla",
    "Taken": "Jam uzata",
    "Username must not contain @": "La uzantnomo ne povas enhavi @",
    "Username must not contain invisible or control characters": (
        "La uzantnomo ne povas enhavi nevideblajn aŭ regajn signojn"
    ),
    "Username must not mix alphabets, such as Latin with Cyrillic or Greek": (
        "La uzantnomo ne povas miksi alfabetojn, ekzemple la latinan kun la cirila aŭ la greka"
    ),
    "Verification requests are currently disabled": "Kontrolpetoj estas nun malŝaltitaj",
    "Watch every aired episode of this season before rating it": (
        "Spektu ĉiujn elsenditajn epizodojn de ĉi tiu sezono antaŭ ol taksi ĝin"
    ),
    "You already reviewed this title. Edit your existing review instead": (
        "Vi jam recenzis ĉi tiun titolon. Redaktu vian ekzistantan recenzon"
    ),
    "You already saved this title": "Vi jam konservis ĉi tiun titolon",
    "You can't block yourself": "Vi ne povas bloki vin mem",
    "You can't report your own comment": "Vi ne povas raporti vian propran komenton",
    "You can't report your own review": "Vi ne povas raporti vian propran recenzon",
    "You can't report yourself": "Vi ne povas raporti vin mem",
    "You cannot follow yourself": "Vi ne povas sekvi vin mem",
    "e.g. https://api.example.org": "ekz. https://api.example.org",
    "Use an https:// address": "Uzu adreson https://",
    "An older copy of Renar is installed in {folder}.": "Pli malnova kopio de Renar estas instalita en {folder}.",
    "Remove the old copy": "Forigi la malnovan kopion",
    "The old copy in {folder} was removed.": "La malnova kopio en {folder} estas forigita.",
    "No permission to remove the old copy, so nothing changed.": (
        "Mankas permeso forigi la malnovan kopion, do nenio ŝanĝiĝis."
    ),
    "The old copy's uninstaller stopped, so it wasn't removed.": (
        "La malinstalilo de la malnova kopio haltis, do ĝi ne estas forigita."
    ),
    "The old copy is already gone.": "La malnova kopio jam ne ekzistas.",
    "Couldn't start the old copy's uninstaller, so nothing changed.": (
        "Ne eblis komenci la malinstalilon de la malnova kopio, do nenio ŝanĝiĝis."
    ),
    "Renar {version} was not installed": "Renar {version} ne estis instalita",
    "The update wasn't installed, so Renar is unchanged. Get the new version from the releases page.": (
        "La ĝisdatigo ne estis instalita, do Renar ne ŝanĝiĝis. Akiru la novan version en la paĝo de eldonoj."
    ),
    "Releases": "Eldonoj",
    # TODO 78: renar-backend's catalog, title and export texts
    "The book catalog is unavailable": "La libro-katalogo ne estas disponebla",
    "The film catalog is unavailable": "La filmo-katalogo ne estas disponebla",
    "The film catalog is not configured": "La filmo-katalogo ne estas agordita",
    "The image catalog is unavailable": "La bild-katalogo ne estas disponebla",
    "Adaptations are unavailable right now": "Adaptoj nun ne haveblas",
    "Not a catalog picture": "Ne estas katalogbildo",
    "That title is not a catalog match for this entry": "Tiu titolo ne kongruas kun la katalogo por ĉi tiu enskribo",
    "Only a book has editions": "Nur libro havas eldonojn",
    "Only a series has seasons": "Nur serio havas sezonojn",
    "Only a series has stills": "Nur serio havas epizodajn bildojn",
    "A book has no credits": "Libro ne havas kreditojn",
    "That title is of another media type": "Tiu titolo estas de alia amaskomunika speco",
    "Provide title_id, or media_type and title": (
        "Donu titolon aŭ ĝian identigilon, aŭ la specon de amaskomunikilo kaj la titolon"
    ),
    "This export is from an older version of Renar and can't be imported": (
        "Ĉi tiu eksporto estas el malnova versio de Renar kaj ne eblas importi ĝin"
    ),
    # server answers, and singular forms of counted lines
    "You must accept the Terms of Service": "Vi devas akcepti la Servajn Kondiĉojn",
    "We couldn't verify that you're human. Please try again": "Ne eblis kontroli, ke vi estas homo. Bonvolu reprovi",
    "An invite code is required to register": "Vi bezonas invitkodon por registriĝi",
    "Invalid invite code": "La invitkodo ne validas",
    "Invite code has expired": "La invitkodo eksvalidiĝis",
    "Invite code has been fully used": "La invitkodo jam estas tute uzita",
    "Username or email already taken": "Tiu uzantnomo aŭ retpoŝtadreso jam estas uzata",
    "No confirmation is pending": "Neniu konfirmo atendas",
    "That code has expired. Request a new one": "La kodo eksvalidiĝis. Petu novan",
    "Too many attempts. Request a new code": "Tro da provoj. Petu novan kodon",
    "Incorrect code": "Malĝusta kodo",
    "Premium required for this theme": "Vi bezonas Premium por ĉi tiu etoso",
    "Premium required for this progress style": "Vi bezonas Premium por ĉi tiu stilo de progreso",
    "Premium required for this episode label style": "Vi bezonas Premium por ĉi tiu stilo de epizoda etikedo",
    "A book has no seasons": "Libro ne havas sezonojn",
    "A book has no artwork": "Libro ne havas bildojn",
    "A book has no stills": "Libro ne havas epizodajn bildojn",
    "That date is before 1900": "Tiu dato estas antaŭ 1900",
    "That date is in the future": "Tiu dato estas en la estonteco",
    "A rewatch can't be before the first watch": "Rerigardo ne povas esti antaŭ la unua spekto",
    "The first watch can't be after a rewatch": "La unua spekto ne povas esti post rerigardo",
    "Too many requests. Please wait a moment and try again.": "Tro da petoj. Atendu momenton kaj reprovu.",
    "A list holds at most {max} titles": "Listo enhavas maksimume {max} titolojn",
    "S{season}E{episode} has not aired yet (air date: {date})": (
        "S{season}E{episode} ankoraŭ ne elsendiĝis (elsenda dato: {date})"
    ),
    "You already have a ready export. You can request a new one later.": (
        "Vi jam havas pretan eksporton. Vi povas peti novan poste."
    ),
    "This looks like a {found} export, not {claimed}.": "Ĉi tio ŝajnas eksporto de {found}, ne de {claimed}.",
    "This account will be permanently deleted in 1 day.": "Ĉi tiu konto estos definitive forigita post unu tago.",
    "Camera access was refused. Allow it in the system settings, or type the ISBN.": (
        "La aliro al la fotilo estis rifuzita. Permesu ĝin en la sistemaj agordoj, aŭ tajpu la ISBN."
    ),
    "Books, their editions and covers come from Open Library, run by the Internet Archive.": (
        "Libroj, iliaj eldonoj kaj kovriloj venas de Open Library, de Internet Archive."
    ),
    "Which films and series are based on which books comes from Wikidata.": (
        "Kiuj filmoj kaj serioj baziĝas sur kiuj libroj, tio venas de Wikidata."
    ),
    "ren: journey · -ar: vessel": "ren: vojaĝo · -ar: vazo",
    "Could not refresh the list": "Ne eblis ĝisdatigi la liston",
    "The password must have at least {n} characters": "La pasvorto devas havi almenaŭ {n} signojn",
    "That password is too long": "Tiu pasvorto estas tro longa",
    "The username must have at least {n} characters": "La uzantnomo devas havi almenaŭ {n} signojn",
    "The username must have at most {n} characters": "La uzantnomo povas havi maksimume {n} signojn",
    "Notes can have at most {n} characters": "La notoj povas havi maksimume {n} signojn",
    "That e-mail address is not valid": "Tiu retpoŝtadreso ne validas",
    "Could not unmark season(s) {seasons}. Please try again": (
        "Ne eblis malmarki la sezono(j)n {seasons}. Bonvolu reprovi"
    ),
    # why an import is refused or stopped
    "This file has too many titles to import: 100,000 is the most.": (
        "Ĉi tiu dosiero havas tro da titoloj por importi: la maksimumo estas 100 000."
    ),
    "This file has too many comments to import: 20,000 is the most.": (
        "Ĉi tiu dosiero havas tro da komentoj por importi: la maksimumo estas 20 000."
    ),
    "The import took too long and was stopped. What it had imported by then is kept.": (
        "La importo daŭris tro longe kaj estis haltigita. Tio, kio jam estis importita, restas."
    ),
    "The upload took too long. Please try again on a faster connection.": (
        "La alŝuto daŭris tro longe. Bonvolu reprovi per pli rapida konekto."
    ),
    "This account no longer exists.": "Ĉi tiu konto ne plu ekzistas.",
    "The server restarted during the import. Please start it again.": (
        "La servilo restartis dum la importo. Bonvolu rekomenci ĝin."
    ),
}

# Identity table: every key already IS its own English text, by construction
# (see module docstring) — this makes "en" a real, registered language
# instead of relying on TRANSLATIONS.get() returning None for it.
EN = {key: key for table in (GL, PT, ES, EO) for key in table}

TRANSLATIONS = {
    "en": EN,
    "gl": GL,
    "pt": PT,
    "es": ES,
    "eo": EO,
}
