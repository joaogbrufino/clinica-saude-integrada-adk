"""Dados estáticos da Clínica Saúde Integrada (ambiente simulado).

Aqui ficam o corpo clínico, as especialidades atendidas e os convênios aceitos.
A agenda (horários livres/ocupados e consultas marcadas) é persistida em JSON
pelo módulo ``agenda_store``.
"""

# Dias da semana: 0 = segunda ... 4 = sexta
MEDICOS = [
    {
        "nome": "Dra. Ana Ribeiro",
        "crm": "CRM-GO 10234",
        "especialidade": "Clínica Geral",
        "convenios": ["Unimed", "Bradesco Saúde", "Particular"],
        "dias": [0, 1, 2, 3, 4],
        "horas": ["08:00", "09:00", "10:00", "11:00"],
    },
    {
        "nome": "Dr. Paulo Nogueira",
        "crm": "CRM-GO 11876",
        "especialidade": "Clínica Geral",
        "convenios": ["SulAmérica", "Amil", "Particular"],
        "dias": [0, 2, 4],
        "horas": ["14:00", "15:00", "16:00", "17:00"],
    },
    {
        "nome": "Dr. Carlos Mendes",
        "crm": "CRM-GO 08512",
        "especialidade": "Cardiologia",
        "convenios": ["Unimed", "SulAmérica", "Particular"],
        "dias": [0, 1, 2, 3, 4],
        "horas": ["14:00", "15:00", "16:00", "17:00"],
    },
    {
        "nome": "Dra. Beatriz Souza",
        "crm": "CRM-GO 12045",
        "especialidade": "Dermatologia",
        "convenios": ["Bradesco Saúde", "Amil", "Particular"],
        "dias": [1, 3],
        "horas": ["08:30", "09:30", "10:30", "11:30"],
    },
    {
        "nome": "Dr. Rafael Lima",
        "crm": "CRM-GO 09933",
        "especialidade": "Ortopedia",
        "convenios": ["Unimed", "Amil", "Particular"],
        "dias": [0, 1, 2, 3, 4],
        "horas": ["08:00", "09:00", "10:00", "13:00", "14:00"],
    },
    {
        "nome": "Dra. Juliana Costa",
        "crm": "CRM-GO 13321",
        "especialidade": "Pediatria",
        "convenios": ["Unimed", "SulAmérica", "Bradesco Saúde", "Particular"],
        "dias": [0, 1, 2, 3, 4],
        "horas": ["08:00", "09:00", "10:00", "11:00"],
    },
    {
        "nome": "Dr. Marcos Oliveira",
        "crm": "CRM-GO 07788",
        "especialidade": "Neurologia",
        "convenios": ["Amil", "Particular"],
        "dias": [1, 3],
        "horas": ["14:00", "15:00", "16:00"],
    },
    {
        "nome": "Dra. Fernanda Alves",
        "crm": "CRM-GO 10990",
        "especialidade": "Gastroenterologia",
        "convenios": ["SulAmérica", "Unimed", "Particular"],
        "dias": [0, 2, 4],
        "horas": ["09:00", "10:00", "11:00"],
    },
    {
        "nome": "Dra. Camila Rocha",
        "crm": "CRM-GO 12777",
        "especialidade": "Ginecologia",
        "convenios": ["Unimed", "Bradesco Saúde", "Amil", "Particular"],
        "dias": [0, 1, 2, 3, 4],
        "horas": ["13:00", "14:00", "15:00", "16:00"],
    },
    {
        "nome": "Dr. Thiago Martins",
        "crm": "CRM-GO 11402",
        "especialidade": "Otorrinolaringologia",
        "convenios": ["SulAmérica", "Bradesco Saúde", "Particular"],
        "dias": [1, 2, 3],
        "horas": ["08:00", "09:00", "10:00"],
    },
]

# Especialidade oficial -> termos/radicais aceitos na entrada do usuário (sem acento, minúsculo)
ESPECIALIDADES = {
    "Clínica Geral": ["clinica geral", "clinico geral", "clinica medica", "clinico", "medico de familia", "geral"],
    "Cardiologia": ["cardio", "coracao"],
    "Dermatologia": ["dermato", "pele"],
    "Ortopedia": ["ortop", "traumato"],
    "Pediatria": ["pediat", "crianca"],
    "Neurologia": ["neuro"],
    "Gastroenterologia": ["gastro"],
    "Ginecologia": ["gineco", "obstet"],
    "Otorrinolaringologia": ["otorrino", "ouvido", "garganta"],
}

# Convênio oficial -> termos aceitos na entrada do usuário (sem acento, minúsculo)
CONVENIOS = {
    "Unimed": ["unimed"],
    "Bradesco Saúde": ["bradesco"],
    "SulAmérica": ["sulamerica", "sul america"],
    "Amil": ["amil"],
    "Particular": ["particular", "privado", "sem convenio", "nao tenho", "nenhum", "pagar a parte"],
}

# Quantos dias úteis à frente a agenda é aberta
DIAS_UTEIS_AGENDA = 7
