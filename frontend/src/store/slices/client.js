import { createSlice } from '@reduxjs/toolkit';

import {
  createCliente,
  fetchClientes,
  updateCliente,
  inactivarCliente,
  reactivarCliente
} from '../../api/clientesService';

import { dispatch } from '../index';

const initialState = {
  error: null,
  loading: false,
  clients: [],
  directoryClients: [],
  directoryLoading: false,
  directoryError: null,
  selectedClient: null
};

const slice = createSlice({
  name: 'client',
  initialState,

  reducers: {
    setLoading(state, action) {
      state.loading = action.payload;
    },

    hasError(state, action) {
      state.error = action.payload;
      state.loading = false;
    },

    setSelectedClient(state, action) {
      state.selectedClient = action.payload;
    },

    getClientsSuccess(state, action) {
      state.clients = action.payload;
      state.loading = false;
      state.error = null;
    },

    addClientSuccess(state, action) {
      state.clients.unshift(action.payload);
      state.loading = false;
      state.error = null;
    },

    setDirectoryLoading(state, action) {
      state.directoryLoading = action.payload;
    },

    getDirectorySuccess(state, action) {
      state.directoryClients = action.payload;
      state.directoryLoading = false;
      state.directoryError = null;
    },

    setDirectoryError(state, action) {
      state.directoryError = action.payload;
      state.directoryLoading = false;
    },

    clearClientsState() {
      return { ...initialState };
    }
  }
});

export default slice.reducer;

export const {
  setLoading: setClientLoading,
  hasError: setClientError,
  setSelectedClient,
  getClientsSuccess,
  addClientSuccess,
  clearClientsState
} = slice.actions;

// Obtener exclusivamente clientes activos.
// Se conserva para reservaciones y otros módulos.

export function getClients(accessKey) {
  return async () => {
    try {
      dispatch(slice.actions.setLoading(true));

      const data = await fetchClientes(accessKey, 'activos');

      dispatch(slice.actions.getClientsSuccess(data));

      return data;
    } catch (error) {
      dispatch(
        slice.actions.hasError(
          error.message || 'Error al obtener clientes'
        )
      );

      throw error;
    } finally {
      dispatch(slice.actions.setLoading(false));
    }
  };
}

// Obtener directorio administrativo completo.

export function getDirectoryClients(accessKey) {
  return async () => {
    try {
      dispatch(slice.actions.setDirectoryLoading(true));

      const data = await fetchClientes(accessKey, 'todos');

      dispatch(slice.actions.getDirectorySuccess(data));

      return data;
    } catch (error) {
      dispatch(
        slice.actions.setDirectoryError(
          error.message || 'Error al obtener el directorio'
        )
      );

      throw error;
    } finally {
      dispatch(slice.actions.setDirectoryLoading(false));
    }
  };
}

// Registrar cliente.

export function addClient(clientData, accessKey) {
  return async () => {
    try {
      dispatch(slice.actions.setLoading(true));

      const created = await createCliente(
        clientData,
        accessKey
      );

      // No almacenar contraseñas temporales en Redux.
      const {
        temporary_password,
        ...clienteSinContrasena
      } = created;

      dispatch(
        slice.actions.addClientSuccess(
          clienteSinContrasena
        )
      );

      return created;
    } catch (error) {
      dispatch(
        slice.actions.hasError(
          error.message || 'Error al registrar el cliente'
        )
      );

      throw error;
    } finally {
      dispatch(slice.actions.setLoading(false));
    }
  };
}

// Actualizar cliente existente.

export function editClient(clientId, clientData, accessKey) {
  return async () => {
    return await updateCliente(
      clientId,
      clientData,
      accessKey
    );
  };
}

// Inactivar mediante borrado lógico.

export function deactivateClient(clientId, accessKey) {
  return async () => {
    return await inactivarCliente(
      clientId,
      accessKey
    );
  };
}

// Reactivar cliente existente.

export function activateClient(clientId, accessKey) {
  return async () => {
    return await reactivarCliente(
      clientId,
      accessKey
    );
  };
}
