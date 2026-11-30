
import { studioRequest } from './httpClient';

// Listar clientes segun su estado.
export async function fetchClientes(token, estado = 'activos') {
  const parametros = new URLSearchParams({ estado });

  return studioRequest(
    `/api/clientes?${parametros.toString()}`,
    { method: 'GET' },
    token
  );
}

// Registrar cliente.
export async function createCliente(clientData, token) {
  return studioRequest(
    '/api/clientes',
    {
      method: 'POST',
      body: JSON.stringify(clientData)
    },
    token
  );
}

// Actualizar cliente.
export async function updateCliente(clientId, customerData, token) {
  return studioRequest(
    `/api/clientes/${clientId}`,
    {
      method: 'PATCH',
      body: JSON.stringify(customerData)
    },
    token
  );
}

// Inactivar cliente mediante borrado logico.
export async function inactivarCliente(clientId, token) {
  return studioRequest(
    `/api/clientes/${clientId}/inactivar`,
    { method: 'PATCH' },
    token
  );
}

// Reactivar cliente existente.
export async function reactivarCliente(clientId, token) {
  return studioRequest(
    `/api/clientes/${clientId}/reactivar`,
    { method: 'PATCH' },
    token
  );
}

// Buscar cliente activo o inactivo por correo.
export async function buscarClientePorCorreo(correo, token) {
  const parametros = new URLSearchParams({
    correo: correo.trim().toLowerCase()
  });

  return studioRequest(
    `/api/clientes/buscar?${parametros.toString()}`,
    { method: 'GET' },
    token
  );
}

// Habilitar el acceso de un cliente existente.
export async function habilitarAccesoCliente(clientId, token) {
    return studioRequest(
        `/api/clientes/${clientId}/habilitar-acceso`,
        {
            method: 'PATCH'
        },
        token
    );
}

// Restablecer la contraseña de un cliente.
export async function restablecerContrasenaCliente(clientId, token) {
    return studioRequest(
        `/api/clientes/${clientId}/restablecer-contrasena`,
        {
            method: 'POST'
        },
        token
    );
}