from django.urls import path
from . import views
from . import game_views
from . import mate_views
from . import puzzle_views
from . import tactic_sessions
from . import thinking_views

urlpatterns = [
    path('tips/', thinking_views.tips, name='thinking_tips'),
    path('tips/<int:pk>/', thinking_views.tip_detail, name='thinking_tip'),
    path('tattica/api/sessione/', tactic_sessions.begin, name='tactics_session_begin'),
    path('tattica/api/sessione/fine/', tactic_sessions.finish, name='tactics_session_finish'),
    path('tattica/sessioni/', tactic_sessions.history, name='tactics_sessions'),
    path('tattica/sessione/', puzzle_views.start_session, name='tactics_start'),
    path('tattica/storico/', puzzle_views.history, name='tactics_history'),
    path('tattica/importa/', puzzle_views.import_catalog, name='tactics_import'),
    path('tattica/preferiti/<int:pk>/', puzzle_views.favorite, name='puzzle_favorite'),
    path('tattica/segnalazioni/', puzzle_views.reports, name='puzzle_reports'),
    path('tattica/segnalazioni/<int:pk>/', puzzle_views.report_puzzle, name='puzzle_report'),
    path('matti/', mate_views.mates_list, name='mates_list'),
    path('matti/<slug:key>/esempi/<int:example>/completato/', mate_views.mate_example_complete, name='mate_example_complete'),
    path('matti/<slug:key>/', mate_views.mate_detail, name='mate_detail'),
    path('partite/', game_views.games_list, name='games_list'),
    path('partite/importa/', game_views.games_import, name='games_import'),
    path('partite/<int:pk>/', game_views.game_detail, name='game_detail'),
    path('partite/<int:pk>/elimina/', game_views.game_delete, name='game_delete'),
    path('partite/<int:pk>/pgn/', game_views.game_download, name='game_download'),
    path('partite/<int:pk>/impostazioni/', game_views.game_settings, name='game_settings'),
    path('partite/<int:pk>/analisi/', game_views.game_analysis, name='game_analysis'),
    path('', views.main_menu, name='home'),
    path('openings/', views.opening_list, name='opening_list'),
    path('openings/reset-progress/', views.openings_reset_all_progress, name='openings_reset_all_progress'),
    path('opening/<int:opening_id>/', views.opening_detail, name='opening_detail'),
    path('opening/<int:opening_id>/reset-progress/', views.opening_reset_progress, name='opening_reset_progress'),
    path('opening/<int:root_id>/line/<int:line_num>/', views.line_detail, name='line_detail'),
    path('minigiochi/', views.minigiochi, name='minigiochi'),
    path("opening/<int:pk>/download/", views.download_opening_lines, name="download_opening_lines"),
    path("opening/<int:pk>/favorite/", views.toggle_opening_favorite, name="toggle_opening_favorite"),
    path("opening/<int:root_id>/line/<int:numero>/train/", views.line_training, name="line_training"),
    path(
        "opening/<int:root_id>/line/<int:numero>/train/event/",
        views.line_training_event,
        name="line_training_event",
    ),
    path("import-pgn/", views.import_pgn, name="import_pgn"),
    path("finali/", views.finali_list, name="finali_list"),
    path("finali/<int:capitolo_id>/", views.finali_chapter_detail, name="finali_chapter_detail"),
    path("finali/<int:capitolo_id>/line/<int:line_num>/", views.finale_line_detail, name="finale_line_detail"),
    path("finali/<int:capitolo_id>/line/<int:numero>/train/", views.finale_line_training, name="finale_line_training"),
    path(
        "finali/<int:capitolo_id>/line/<int:numero>/train/event/",
        views.finale_line_training_event,
        name="finale_line_training_event",
    ),
    path("errori/", views.errori, name="errori"),
    path("tattica/", views.tattica, name="tattica"),
    path("tattica/allena/", views.tattica_allena, name="tattica_allena"),
    path("tattica/api/next/", views.tattica_api_next, name="tattica_api_next"),
    path("tattica/api/risultato/", views.tattica_api_result, name="tattica_api_result"),
    path("tattica/api/tema/", views.tattica_api_guess, name="tattica_api_guess"),
    path("tattica/api/scarica/", views.tattica_scarica, name="tattica_scarica"),
]
